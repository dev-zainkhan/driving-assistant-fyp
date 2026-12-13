// Slides 6-15: Vision type (first start), System check, Camera not found.
import 'dart:async';

import 'package:flutter/material.dart';

import '../protocol.dart';
import '../session.dart';
import '../widgets/common.dart';
import 'live_view.dart';
import 'start_screen.dart';

const _visionTypes = [
  ('peripheral_vision', 'Peripheral vision', 'Hard to see things at the sides', Icons.visibility_outlined),
  ('night_blindness', 'Night blindness', 'Hard to see in low light or at night', Icons.visibility_off_outlined),
  ('night_vision', 'Night vision', 'Use the night camera view all the time', Icons.nightlight_outlined),
];

/// What the app changes for the chosen vision types.
String visionEffect(Map<String, dynamic> v) {
  final parts = <String>[];
  if (v['peripheral_vision'] == true) parts.add('side warnings start 1.5× earlier');
  if (v['night_blindness'] == true) parts.add('the picture is brightened when it is dark');
  if (v['night_vision'] == true) parts.add('the night view is always on');
  if (parts.isEmpty) return 'No vision type chosen: the app uses the normal settings.';
  return 'The app will: ${parts.join('; ')}.';
}

/// Vision type: in setup mode (first start) Continue goes to the System check.
class VisionTypeScreen extends StatelessWidget {
  const VisionTypeScreen({super.key, required this.session, this.setup = false});
  final Session session;
  final bool setup;

  @override
  Widget build(BuildContext context) {
    final client = session.client;
    return Scaffold(
      body: SafeArea(
        child: ClientBuilder(
          client: client,
          builder: (context, c) {
            final vision = Map<String, dynamic>.from((c.settings?['vision'] as Map?) ?? const {});
            return ListView(
              padding: const EdgeInsets.only(bottom: 24),
              children: [
                PageHeader(
                  title: 'Your vision type',
                  kicker: setup ? 'SETUP' : null,
                  onBack: setup ? () => _backToStart(context, session) : null,
                ),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const Text('Pick any that apply, or none.', style: TextStyle(color: Colors.black54)),
                      const SizedBox(height: 8),
                      if (c.settings == null)
                        const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator()))
                      else
                        for (final (key, title, note, icon) in _visionTypes)
                          Card(
                            child: CheckboxListTile(
                              value: vision[key] == true,
                              onChanged: (v) => guard(context, () => c.patchSettings({
                                    'vision': {key: v ?? false}
                                  })),
                              secondary: Icon(icon),
                              title: Text(title, style: const TextStyle(fontWeight: FontWeight.w800)),
                              subtitle: Text(note),
                              controlAffinity: ListTileControlAffinity.leading,
                            ),
                          ),
                      SectionCard(children: [
                        const Text('WHAT CHANGES',
                            style: TextStyle(fontSize: 12, letterSpacing: 1.5, fontWeight: FontWeight.w800, color: Colors.black54)),
                        const SizedBox(height: 4),
                        Text(visionEffect(vision), style: const TextStyle(fontWeight: FontWeight.w700)),
                        const SizedBox(height: 12),
                        FilledButton.icon(
                          onPressed: () async {
                            if (setup) {
                              await markSetupDone();
                              if (!context.mounted) return;
                              Navigator.of(context).pushReplacement(
                                  MaterialPageRoute(builder: (_) => SystemCheckScreen(session: session)));
                            } else {
                              Navigator.of(context).pop();
                            }
                          },
                          icon: const Icon(Icons.check),
                          label: Text(setup ? 'Continue' : 'Done'),
                        ),
                      ]),
                    ],
                  ),
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}

/// Go back to the start screen (change server).
void _backToStart(BuildContext context, Session session) {
  session.dispose();
  Navigator.of(context).pushAndRemoveUntil(MaterialPageRoute(builder: (_) => const StartScreen()), (_) => false);
}

/// Slide 14: checks the server, the AI and the four cameras one by one.
class SystemCheckScreen extends StatefulWidget {
  const SystemCheckScreen({super.key, required this.session});
  final Session session;

  @override
  State<SystemCheckScreen> createState() => _SystemCheckScreenState();
}

/// Runs the system check one item after another.
class _SystemCheckScreenState extends State<SystemCheckScreen> {
  static const _items = [
    ('server', 'Server', Icons.dns_outlined),
    ('ai', 'AI detection', Icons.memory),
    ('front', 'Front camera', Icons.photo_camera_outlined),
    ('back', 'Rear camera', Icons.photo_camera_outlined),
    ('left', 'Left camera', Icons.photo_camera_outlined),
    ('right', 'Right camera', Icons.photo_camera_outlined),
  ];
  final Map<String, bool?> _result = {};
  int _done = 0;
  String? _serverError;

  @override
  void initState() {
    super.initState();
    _run();
  }

  /// Check the cameras, the server and the speaker.
  Future<void> _run() async {
    final client = widget.session.client;
    setState(() {
      _result.clear();
      _done = 0;
      _serverError = null;
    });
    Map<String, dynamic>? health;
    try {
      health = await client.getHealth();
    } catch (e) {
      _serverError = '$e';
    }
    // Give the WebSocket a moment to deliver the camera list.
    for (var i = 0; i < 20 && client.connection != 'open' && health != null; i++) {
      await Future.delayed(const Duration(milliseconds: 150));
    }
    await Future.delayed(const Duration(milliseconds: 400));
    for (final (key, _, _) in _items) {
      if (!mounted) return;
      final ok = switch (key) {
        'server' => health != null,
        'ai' => health?['detector'] == 'ready',
        _ => client.cameras[key] == 'online',
      };
      setState(() {
        _result[key] = ok;
        _done++;
      });
      await Future.delayed(const Duration(milliseconds: 350));
    }
  }

  /// Go on to the live view, or to Camera not found.
  void _continue() {
    final missing = [for (final p in positions) if (_result[p] != true) p];
    final next = missing.isEmpty
        ? LiveView(session: widget.session)
        : CameraNotFoundScreen(session: widget.session, missing: missing);
    Navigator.of(context).pushReplacement(MaterialPageRoute(builder: (_) => next));
  }

  @override
  Widget build(BuildContext context) {
    final finished = _done == _items.length;
    final serverBad = _result['server'] == false;
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.only(bottom: 24),
          children: [
            PageHeader(title: 'System check', kicker: 'SETUP', onBack: () => _backToStart(context, widget.session)),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Text('Checking the server, the AI and the four cameras.', style: TextStyle(color: Colors.black54)),
                  const SizedBox(height: 12),
                  LinearProgressIndicator(value: _done / _items.length, minHeight: 8, borderRadius: BorderRadius.circular(8)),
                  const SizedBox(height: 6),
                  Row(children: [
                    Text(finished ? (serverBad ? 'Server not reachable' : 'Complete') : 'Checking…'),
                    const Spacer(),
                    Text('$_done / ${_items.length}', style: const TextStyle(fontWeight: FontWeight.w800)),
                  ]),
                  if (_serverError != null && finished)
                    Padding(
                      padding: const EdgeInsets.only(top: 6),
                      child: Text(_serverError!, style: TextStyle(color: Colors.red.shade700)),
                    ),
                  const SizedBox(height: 12),
                  FilledButton.icon(
                    onPressed: finished ? (serverBad ? _run : _continue) : null,
                    icon: Icon(serverBad ? Icons.refresh : Icons.arrow_forward),
                    label: Text(serverBad ? 'Try again' : 'Continue'),
                  ),
                  const SizedBox(height: 8),
                  GridView.count(
                    crossAxisCount: 3,
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    childAspectRatio: 3.2,
                    children: [
                      for (final (key, title, icon) in _items)
                        Card(
                          child: ListTile(
                            leading: Icon(icon),
                            title: Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
                            trailing: switch (_result[key]) {
                              true => const Icon(Icons.check_circle, color: Colors.green),
                              false => Icon(Icons.cancel, color: Colors.red.shade600),
                              null => const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2)),
                            },
                          ),
                        ),
                    ],
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Slide 15: a camera is missing; it is also spoken.
class CameraNotFoundScreen extends StatefulWidget {
  const CameraNotFoundScreen({super.key, required this.session, required this.missing});
  final Session session;
  final List<String> missing;

  @override
  State<CameraNotFoundScreen> createState() => _CameraNotFoundScreenState();
}

/// Waits for the missing camera to come online.
class _CameraNotFoundScreenState extends State<CameraNotFoundScreen> {
  @override
  void initState() {
    super.initState();
    widget.session.voice.say(missingText(widget.missing), widget.session.client.settings);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 520),
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Icon(Icons.videocam_off_outlined, size: 56, color: Colors.red.shade600),
                  const SizedBox(height: 12),
                  Text(missingText(widget.missing),
                      textAlign: TextAlign.center, style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w900)),
                  const SizedBox(height: 8),
                  const Text('Check that the phone is on, on the same Wi-Fi, and its camera page is playing.',
                      textAlign: TextAlign.center, style: TextStyle(color: Colors.black54)),
                  const SizedBox(height: 20),
                  FilledButton.icon(
                    onPressed: () => Navigator.of(context).pushReplacement(
                        MaterialPageRoute(builder: (_) => SystemCheckScreen(session: widget.session))),
                    icon: const Icon(Icons.refresh),
                    label: const Text('Try again'),
                  ),
                  TextButton(
                    onPressed: () => Navigator.of(context)
                        .pushReplacement(MaterialPageRoute(builder: (_) => LiveView(session: widget.session))),
                    child: const Text('Continue without it'),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
