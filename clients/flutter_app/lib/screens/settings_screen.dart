// Slide 34: Settings (Voice & audio, Detection & alerts, System), plus backup mode.
import 'dart:async';

import 'package:flutter/material.dart';

import '../client.dart';
import '../protocol.dart';
import '../session.dart';
import '../widgets/common.dart';
import 'advanced_screen.dart';
import 'alerts_screen.dart';
import 'incidents_screen.dart';
import 'lane_setup_screen.dart';
import 'setup_screens.dart';
import 'start_screen.dart';
import 'status_screen.dart';

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key, required this.session});
  final Session session;

  void _open(BuildContext context, Widget page) =>
      Navigator.of(context).push(MaterialPageRoute(builder: (_) => page));

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: ClientBuilder(
          client: session.client,
          builder: (context, c) {
            final s = c.settings;
            if (s == null) return const Center(child: CircularProgressIndicator());
            final alerts = (s['alerts'] as Map).cast<String, dynamic>();
            return ListView(
              padding: const EdgeInsets.fromLTRB(0, 0, 0, 24),
              children: [
                const PageHeader(title: 'Settings'),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Expanded(
                            child: SectionCard(title: 'Voice & audio', icon: Icons.volume_up_outlined, children: [
                              _SettingSlider(
                                label: 'Voice volume',
                                value: (s['volume'] as num).toDouble(),
                                min: 0,
                                max: 1,
                                divisions: 20,
                                show: (v) => '${(v * 100).round()}%',
                                onCommit: (v) => guard(context, () => c.patchSettings({'volume': v})),
                              ),
                              _SettingSlider(
                                label: 'Speech speed',
                                value: (s['speech_speed'] as num).toDouble(),
                                min: 0.5,
                                max: 2,
                                divisions: 15,
                                show: (v) => '${v.toStringAsFixed(1)}×',
                                onCommit: (v) => guard(context, () => c.patchSettings({'speech_speed': v})),
                              ),
                              CheckboxListTile(
                                contentPadding: EdgeInsets.zero,
                                value: s['beep'] == true,
                                title: const Text('Beep'),
                                onChanged: (v) => guard(context, () => c.patchSettings({'beep': v})),
                              ),
                              CheckboxListTile(
                                contentPadding: EdgeInsets.zero,
                                value: s['voice'] != false,
                                title: const Text('Voice assistance'),
                                onChanged: (v) => guard(context, () => c.patchSettings({'voice': v})),
                              ),
                            ]),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: SectionCard(title: 'Detection & alerts', icon: Icons.visibility_outlined, children: [
                              for (final a in alerts.values)
                                Padding(
                                  padding: const EdgeInsets.symmetric(vertical: 3),
                                  child: Row(children: [
                                    Expanded(child: Text(a['title'] as String)),
                                    Text(
                                      a['announce'] == true ? '${a['alert_at_m']} m' : 'Silent · ${a['alert_at_m']} m',
                                      style: TextStyle(
                                        fontWeight: FontWeight.w700,
                                        color: a['announce'] == true ? null : Colors.black45,
                                      ),
                                    ),
                                  ]),
                                ),
                              const SizedBox(height: 8),
                              OutlinedButton.icon(
                                onPressed: () => _open(context, AlertsScreen(client: c)),
                                icon: const Icon(Icons.tune),
                                label: const Text('Edit detection & alerts'),
                              ),
                            ]),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: SectionCard(title: 'System', icon: Icons.dns_outlined, children: [
                              _Row('Vision type', () => _open(context, VisionTypeScreen(session: session))),
                              _Row('Lane setup', () => _open(context, LaneSetupScreen(client: c))),
                              _Row('System status', () => _open(context, StatusScreen(client: c))),
                              _Row('Advanced', () => _open(context, AdvancedScreen(client: c))),
                              _Row('Saved incidents', () => _open(context, IncidentsScreen(session: session))),
                            ]),
                          ),
                        ],
                      ),
                      _BackupMode(client: c),
                      const SizedBox(height: 8),
                      TextButton.icon(
                        onPressed: () {
                          session.dispose();
                          Navigator.of(context)
                              .pushAndRemoveUntil(MaterialPageRoute(builder: (_) => const StartScreen()), (_) => false);
                        },
                        icon: Icon(Icons.power_settings_new, color: Colors.red.shade700),
                        label: Text('Stop and change server', style: TextStyle(color: Colors.red.shade700)),
                      ),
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

class _Row extends StatelessWidget {
  const _Row(this.title, this.onTap);
  final String title;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => ListTile(
        contentPadding: EdgeInsets.zero,
        title: Text(title, style: const TextStyle(fontWeight: FontWeight.w600)),
        trailing: const Icon(Icons.chevron_right),
        onTap: onTap,
      );
}

/// Slider that shows the value while dragging and saves once the finger is lifted.
class _SettingSlider extends StatefulWidget {
  const _SettingSlider({
    required this.label,
    required this.value,
    required this.min,
    required this.max,
    required this.divisions,
    required this.show,
    required this.onCommit,
  });
  final String label;
  final double value, min, max;
  final int divisions;
  final String Function(double) show;
  final ValueChanged<double> onCommit;

  @override
  State<_SettingSlider> createState() => _SettingSliderState();
}

class _SettingSliderState extends State<_SettingSlider> {
  double? _drag;

  @override
  Widget build(BuildContext context) {
    final v = (_drag ?? widget.value).clamp(widget.min, widget.max);
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Row(children: [
        Text(widget.label, style: const TextStyle(fontWeight: FontWeight.w700)),
        const Spacer(),
        Text(widget.show(v)),
      ]),
      Slider(
        value: v,
        min: widget.min,
        max: widget.max,
        divisions: widget.divisions,
        onChanged: (n) => setState(() => _drag = n),
        onChangeEnd: (n) {
          setState(() => _drag = null);
          widget.onCommit(double.parse(n.toStringAsFixed(2)));
        },
      ),
    ]);
  }
}

/// Backup mode: the laptop plays video files as the four cameras (phones or Wi-Fi failed).
class _BackupMode extends StatefulWidget {
  const _BackupMode({required this.client});
  final DaClient client;

  @override
  State<_BackupMode> createState() => _BackupModeState();
}

class _BackupModeState extends State<_BackupMode> {
  List<Map<String, dynamic>> _videos = const [];
  Map<String, dynamic> _running = const {};
  final Map<String, String> _pick = {};

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final v = await widget.client.listVideos();
      final r = await widget.client.getFileSources();
      if (!mounted) return;
      setState(() {
        _videos = ((v['videos'] as List?) ?? const []).cast<Map<String, dynamic>>();
        _running = (r['running'] as Map?)?.cast<String, dynamic>() ?? const {};
        for (final p in positions) {
          _pick[p] ??= _defaultFor(p);
        }
      });
    } catch (_) {}
  }

  String _defaultFor(String p) {
    final exact = _videos.where((v) => (v['name'] as String).startsWith(p));
    if (exact.isNotEmpty) return exact.first['path'] as String;
    return _videos.isEmpty ? '' : _videos.first['path'] as String;
  }

  @override
  Widget build(BuildContext context) {
    final running = _running.isNotEmpty;
    return SectionCard(title: 'Backup mode', icon: Icons.movie_outlined, children: [
      Text(
        running
            ? 'Running: ${_running.entries.map((e) => '${e.key} ${e.value}').join(', ')}'
            : 'If the phones or Wi-Fi fail, the laptop plays these videos as the four cameras.',
        style: const TextStyle(color: Colors.black54),
      ),
      if (!running && _videos.isNotEmpty) ...[
        const SizedBox(height: 8),
        Wrap(spacing: 12, runSpacing: 8, children: [
          for (final p in positions)
            SizedBox(
              width: 210,
              child: DropdownButtonFormField<String>(
                initialValue: _pick[p]!.isEmpty ? null : _pick[p],
                isExpanded: true,
                decoration: InputDecoration(labelText: cameraNames[p], isDense: true, border: const OutlineInputBorder()),
                items: [
                  for (final v in _videos)
                    DropdownMenuItem(value: v['path'] as String, child: Text(v['path'] as String, overflow: TextOverflow.ellipsis)),
                ],
                onChanged: (v) => setState(() => _pick[p] = v ?? ''),
              ),
            ),
        ]),
      ],
      const SizedBox(height: 10),
      Align(
        alignment: Alignment.centerLeft,
        child: FilledButton.icon(
          onPressed: _videos.isEmpty && !running
              ? null
              : () async {
                  final ok = await guard(context, () async {
                    if (running) {
                      await widget.client.stopFileSources();
                    } else {
                      await widget.client.startFileSources({
                        for (final p in positions)
                          if ((_pick[p] ?? '').isNotEmpty) p: _pick[p]!
                      });
                    }
                  });
                  if (ok) unawaited(_load());
                },
          icon: Icon(running ? Icons.stop : Icons.play_arrow),
          label: Text(running ? 'Stop backup mode' : 'Start backup mode'),
        ),
      ),
    ]);
  }
}
