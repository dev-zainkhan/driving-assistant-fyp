// Slides 16-30: constant layout. Left strip | front (top) + back (bottom) | right strip.
// Slots never move or resize; only their content switches between black and video.
// Tap: Windscreen (AR mirror) and Settings. Hold 1 s: save an incident (last 90 s).
import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:wakelock_plus/wakelock_plus.dart';

import '../client.dart';
import '../protocol.dart';
import '../session.dart';
import '../theme.dart';
import '../widgets/camera_slot.dart';
import 'incidents_screen.dart';
import 'settings_screen.dart';

/// The main screen: front big, left, right and back around it.
class LiveView extends StatefulWidget {
  const LiveView({super.key, required this.session});
  final Session session;

  @override
  State<LiveView> createState() => _LiveViewState();
}

/// Voice, banners, tap menu and incident saving of the live view.
class _LiveViewState extends State<LiveView> {
  DaClient get client => widget.session.client;
  bool _menu = false;
  bool? _mirrored;
  bool _stats = false;
  String? _toast;
  Map<String, dynamic>? _notice;
  Timer? _menuTimer, _toastTimer, _noticeTimer, _pressTimer;
  bool _pressFired = false;
  StreamSubscription? _incidentSub, _detectedSub, _boardSub;
  BoardMessage? _board;
  Timer? _boardTimer;

  @override
  void initState() {
    super.initState();
    WakelockPlus.enable(); // keep the screen on while driving
    client.addListener(_onClient);
    _incidentSub = client.incidents.listen((m) {
      widget.session.voice.say('Incident saved', client.settings);
      setState(() => _notice = m);
      _noticeTimer?.cancel();
      _noticeTimer = Timer(const Duration(seconds: 6), () => setState(() => _notice = null));
    });
    _detectedSub = client.incidentsDetected.listen((m) {
      const what = {'sudden_brake': 'Sudden brake', 'hard_jolt': 'Hard jolt'};
      final name = what[m['cause']] ?? 'Incident';
      _showToast(switch (m['status']) {
        'dropped' => '$name not saved: another save is still running',
        'queued' => '$name detected, will be saved after the current one',
        _ => '$name detected, saving…',
      });
    });
    // Slide 27: a sign board read by the server shows as a blue banner, and is read aloud when
    // its row in Detection & alerts has Announce on.
    _boardSub = client.boards.listen((b) {
      final s = client.settings;
      if (((s?['alerts'] as Map?)?['sign_boards'] as Map?)?['announce'] == true) {
        widget.session.voice.say(b.spoken, s);
      }
      setState(() => _board = b);
      _boardTimer?.cancel();
      _boardTimer = Timer(Duration(milliseconds: (((s?['board_show_s'] as num?) ?? 5) * 1000).round()), () {
        if (mounted) setState(() => _board = null);
      });
    });
  }

  void _onClient() => widget.session.voice.onWarnings(client.warnings, client.settings);

  @override
  void dispose() {
    WakelockPlus.disable();
    client.removeListener(_onClient);
    _incidentSub?.cancel();
    _detectedSub?.cancel();
    _boardSub?.cancel();
    for (final t in [_menuTimer, _toastTimer, _noticeTimer, _pressTimer, _boardTimer]) {
      t?.cancel();
    }
    super.dispose();
  }

  /// A short message at the bottom.
  void _showToast(String text) {
    setState(() => _toast = text);
    _toastTimer?.cancel();
    _toastTimer = Timer(const Duration(milliseconds: 2500), () => setState(() => _toast = null));
  }

  /// Save the last 90 s as an incident (POST /api/incidents).
  Future<void> _saveIncident() async {
    HapticFeedback.heavyImpact();
    _showToast('Saving the last 90 seconds…');
    try {
      await client.saveIncident();
    } on ApiError catch (e) {
      _showToast(e.message.contains('moment ago')
          ? 'Already saved a moment ago'
          : e.message.contains('in progress')
              ? 'Not saved: another save is still running'
              : 'Not saved: ${e.message}');
    }
  }

  /// Show or hide the two buttons (Windscreen, Settings).
  void _tap() {
    if (_pressFired) {
      _pressFired = false; // that was a long press (incident), not a tap
      return;
    }
    setState(() => _menu = true);
    _menuTimer?.cancel();
    _menuTimer = Timer(const Duration(seconds: 3), () => setState(() => _menu = false));
  }

  /// Open the settings, then come back.
  Future<void> _openSettings() async {
    setState(() => _menu = false);
    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => SettingsScreen(session: widget.session)));
  }

  /// This camera's processed video from the playlist, with its full address (or null).
  Map<String, dynamic>? _videoFor(DaClient client, String p) {
    final v = client.playlist[p];
    if (v is! Map<String, dynamic>) return null;
    return {...v, 'url': client.videoUrl(v['video_url'] as String?)};
  }

  List<List<double>> _zonesFor(String p) {
    if (!_stats) return const [];
    final zones = client.settings?['zones'] as Map?;
    return [
      for (final k in ['${p}_vehicles', '${p}_people'])
        if ((zones?[k] as Map?)?['polygon'] is List)
          [for (final pt in (zones![k]['polygon'] as List)) for (final v in (pt as List)) (v as num).toDouble()],
    ];
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: kBlack,
      body: ListenableBuilder(
        listenable: client,
        builder: (context, _) {
          final s = client.settings;
          final mirrored = _mirrored ?? (s?['ar_mirror'] == true);
          final vision = (s?['vision'] as Map?) ?? const {};
          // Vision type "Night vision": the brightened night view is always on.
          final night = vision['night_vision'] == true;
          final b = _board;
          final info = roadInfoBanner(client.warnings['front']) ??
              (b == null ? null : InfoBanner('blue', b.text, b.lang == 'ur' ? 'Sign board · Urdu' : 'Sign board'));
          Widget slot(String p) => CameraSlot(
                client: client,
                position: p,
                online: client.cameras[p] == 'online',
                warning: client.warnings[p]!,
                focusY: roadFocus(s, p),
                night: night,
                zones: _zonesFor(p),
                showRoad: s?['show_road'] != false,
                allCameras: s?['show_all_cameras'] == true,
                video: _videoFor(client, p),
                extra: p == 'front' && info != null ? _SignBanner(info) : null,
              );
          return Listener(
            onPointerDown: (_) {
              _pressFired = false;
              _pressTimer?.cancel();
              _pressTimer = Timer(const Duration(seconds: 1), () {
                _pressFired = true;
                _saveIncident();
              });
            },
            onPointerUp: (_) => _pressTimer?.cancel(),
            onPointerCancel: (_) => _pressTimer?.cancel(),
            child: GestureDetector(
              behavior: HitTestBehavior.opaque,
              onTap: _tap,
              onDoubleTap: () => setState(() => _stats = !_stats),
              child: Stack(
                children: [
                  Padding(
                    padding: const EdgeInsets.all(6),
                    child: Transform.flip(
                      flipX: mirrored,
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Expanded(flex: 18, child: slot('left')),
                          const SizedBox(width: 6),
                          Expanded(
                            flex: 64,
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                Expanded(flex: 66, child: slot('front')),
                                const SizedBox(height: 6),
                                Expanded(flex: 34, child: slot('back')),
                              ],
                            ),
                          ),
                          const SizedBox(width: 6),
                          Expanded(flex: 18, child: slot('right')),
                        ],
                      ),
                    ),
                  ),
                  if (_menu)
                    Center(
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          _MenuButton(
                            icon: Icons.flip,
                            label: mirrored ? 'Normal view' : 'Windscreen',
                            onTap: () {
                              setState(() => _mirrored = !mirrored);
                              _tap();
                            },
                          ),
                          const SizedBox(width: 16),
                          _MenuButton(icon: Icons.settings, label: 'Settings', onTap: _openSettings),
                        ],
                      ),
                    ),
                  if (client.connection != 'open')
                    Positioned(
                      top: 10,
                      left: 0,
                      right: 0,
                      child: Center(
                        child: _Banner(
                          client.connection == 'connecting' ? 'Connecting to server…' : 'Server connection lost, reconnecting…',
                        ),
                      ),
                    ),
                  if (_stats && client.stats != null) Positioned(top: 10, right: 10, child: _StatsBox(client.stats!)),
                  if (_toast != null) Positioned(bottom: 16, left: 0, right: 0, child: Center(child: _Banner(_toast!))),
                  if (_notice != null)
                    Positioned(
                      bottom: 16,
                      right: 16,
                      child: _IncidentNotice(
                        measured: peakText(_notice!['cause'] as String?, _notice!['peak'] as Map?),
                        onOpen: () => Navigator.of(context).push(MaterialPageRoute(
                          builder: (_) => PlaybackScreen(session: widget.session, id: _notice!['id'] as int),
                        )),
                      ),
                    ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}

/// Red banner for a red or yellow light, blue for signs, boards and speed breakers (slides 26-28).
class _SignBanner extends StatelessWidget {
  const _SignBanner(this.info);
  final InfoBanner info;

  @override
  Widget build(BuildContext context) {
    final red = info.kind == 'red';
    return Container(
      constraints: const BoxConstraints(maxWidth: 520),
      padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 10),
      decoration: BoxDecoration(
        color: red ? const Color(0xF0DC2626) : const Color(0xF01D4ED8),
        borderRadius: BorderRadius.circular(16),
        boxShadow: const [BoxShadow(color: Colors.black45, blurRadius: 12)],
      ),
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        Text(info.title,
            textAlign: TextAlign.center,
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w800)),
        Text(info.text, style: const TextStyle(color: Colors.white70, fontSize: 14, fontWeight: FontWeight.w600)),
      ]),
    );
  }
}

/// One of the two tap buttons.
class _MenuButton extends StatelessWidget {
  const _MenuButton({required this.icon, required this.label, required this.onTap});
  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.black.withValues(alpha: 0.75),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20), side: const BorderSide(color: Colors.white24)),
      child: InkWell(
        borderRadius: BorderRadius.circular(20),
        onTap: onTap,
        child: SizedBox(
          width: 150,
          height: 110,
          child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
            Icon(icon, color: Colors.white, size: 34),
            const SizedBox(height: 8),
            Text(label, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 16)),
          ]),
        ),
      ),
    );
  }
}

/// The red or blue banner on the front slot.
class _Banner extends StatelessWidget {
  const _Banner(this.text);
  final String text;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
        decoration: BoxDecoration(color: Colors.black.withValues(alpha: 0.8), borderRadius: BorderRadius.circular(999)),
        child: Text(text, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w600)),
      );
}

/// Speeds and delay box (debug).
class _StatsBox extends StatelessWidget {
  const _StatsBox(this.stats);
  final Map<String, dynamic> stats;

  @override
  Widget build(BuildContext context) {
    final cams = (stats['cameras'] as Map?) ?? const {};
    const style = TextStyle(color: Colors.white, fontFamily: 'monospace', fontSize: 11);
    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(color: Colors.black.withValues(alpha: 0.8), borderRadius: BorderRadius.circular(10)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        for (final p in positions)
          if (cams[p] is Map)
            Text('$p ${cams[p]['status']} · in ${cams[p]['in_fps']} · det ${cams[p]['det_fps']} · ${cams[p]['latency_ms'] ?? '-'} ms',
                style: style),
        Text('gpu ${stats['gpu']}', style: style),
      ]),
    );
  }
}

/// "Incident saved" notice (slide 45).
class _IncidentNotice extends StatelessWidget {
  const _IncidentNotice({required this.onOpen, this.measured = ''});
  final VoidCallback onOpen;
  final String measured;

  @override
  Widget build(BuildContext context) => Material(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 8, 10),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            const Icon(Icons.videocam, color: kPrimary),
            const SizedBox(width: 10),
            Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
              const Text('Incident saved', style: TextStyle(fontWeight: FontWeight.w800)),
              if (measured.isNotEmpty) Text(measured, style: const TextStyle(fontSize: 12)),
              const Text('Last 90 s from 4 cameras', style: TextStyle(color: Colors.black54, fontSize: 12)),
            ]),
            TextButton(onPressed: onOpen, child: const Text('View')),
          ]),
        ),
      );
}
