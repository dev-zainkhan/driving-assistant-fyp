// Slides 46-48: saved incidents, watching one (4 videos + the warnings before it),
// and "Park to watch videos" while the cameras are streaming.
import 'dart:async';

import 'package:flutter/material.dart';
import 'package:video_player/video_player.dart';

import '../client.dart';
import '../protocol.dart';
import '../session.dart';
import '../widgets/common.dart';

const causeText = {
  'sudden_brake': 'Sudden brake',
  'hard_jolt': 'Hard jolt',
  'saved_by_driver': 'Saved by driver',
};

/// An incident's date and time in words.
String formatWhen(String iso) {
  final t = DateTime.tryParse(iso);
  if (t == null) return iso;
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  String two(int n) => n.toString().padLeft(2, '0');
  return '${t.day} ${months[t.month - 1]} ${t.year}, ${two(t.hour)}:${two(t.minute)}';
}

String clock(num s) => '${s ~/ 60}:${(s % 60).round().toString().padLeft(2, '0')}';

/// Cameras streaming = the car is being driven (videos only open when parked).
bool isDriving(Map<String, dynamic>? stats) {
  final cams = (stats?['cameras'] as Map?) ?? const {};
  return cams.values.any((c) => c is Map && c['status'] == 'online' && ((c['in_fps'] as num?) ?? 0) > 1);
}

/// Saved incidents (slide 46).
class IncidentsScreen extends StatefulWidget {
  const IncidentsScreen({super.key, required this.session});
  final Session session;

  @override
  State<IncidentsScreen> createState() => _IncidentsScreenState();
}

/// Loads the incident list.
class _IncidentsScreenState extends State<IncidentsScreen> {
  List<Map<String, dynamic>>? _items;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  /// GET /api/incidents.
  Future<void> _load() async {
    try {
      final r = await widget.session.client.listIncidents();
      if (mounted) setState(() => _items = ((r['incidents'] as List?) ?? const []).cast<Map<String, dynamic>>());
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    }
  }

  @override
  Widget build(BuildContext context) {
    final client = widget.session.client;
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.only(bottom: 24),
          children: [
            const PageHeader(title: 'Saved incidents'),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: _error != null
                  ? Text(_error!, style: TextStyle(color: Colors.red.shade700))
                  : _items == null
                      ? const Center(child: CircularProgressIndicator())
                      : _items!.isEmpty
                          ? const SectionCard(children: [
                              Text('No incidents yet. Hold the live view for 1 second to save the last 90 seconds.'),
                            ])
                          : Wrap(spacing: 12, runSpacing: 12, children: [
                              for (final i in _items!)
                                SizedBox(
                                  width: 260,
                                  child: Card(
                                    clipBehavior: Clip.antiAlias,
                                    child: InkWell(
                                      onTap: () async {
                                        final page = isDriving(client.stats)
                                            ? const NotWhileDrivingScreen()
                                            : PlaybackScreen(session: widget.session, id: i['id'] as int);
                                        await Navigator.of(context).push(MaterialPageRoute(builder: (_) => page));
                                        _load();
                                      },
                                      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                                        AspectRatio(
                                          aspectRatio: 16 / 9,
                                          child: i['front_picture'] != null
                                              ? Image.network(client.incidentPictureUrl(i['id'] as int), fit: BoxFit.cover)
                                              : const ColoredBox(color: Colors.black12),
                                        ),
                                        Padding(
                                          padding: const EdgeInsets.all(12),
                                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                            Text(causeText[i['cause']] ?? '${i['cause']}',
                                                style: const TextStyle(fontWeight: FontWeight.w800)),
                                            Text(formatWhen(i['happened_at'] as String),
                                                style: const TextStyle(color: Colors.black54)),
                                            Text('${(i['videos'] as Map).length} cameras · ${i['length_s']} s before',
                                                style: const TextStyle(color: Colors.black54, fontSize: 12)),
                                          ]),
                                        ),
                                      ]),
                                    ),
                                  ),
                                ),
                            ]),
            ),
          ],
        ),
      ),
    );
  }
}

/// Slide 48: videos only open when the car is parked.
class NotWhileDrivingScreen extends StatelessWidget {
  const NotWhileDrivingScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
        body: SafeArea(
          child: Center(
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              const Icon(Icons.local_parking, size: 56),
              const SizedBox(height: 10),
              const Text('Park to watch videos', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w900)),
              const Text('Videos open only when the cameras are stopped.', style: TextStyle(color: Colors.black54)),
              const SizedBox(height: 16),
              FilledButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Back')),
            ]),
          ),
        ),
      );
}

/// Slide 47: the four videos side by side, played together, and the warnings before it.
class PlaybackScreen extends StatefulWidget {
  const PlaybackScreen({super.key, required this.session, required this.id});
  final Session session;
  final int id;

  @override
  State<PlaybackScreen> createState() => _PlaybackScreenState();
}

/// Plays an incident's four videos together.
class _PlaybackScreenState extends State<PlaybackScreen> {
  DaClient get client => widget.session.client;
  Map<String, dynamic>? _inc;
  final Map<String, VideoPlayerController> _players = {};
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  /// Load the incident and open its videos.
  Future<void> _load() async {
    try {
      final inc = await client.getIncident(widget.id);
      final videos = (inc['videos'] as Map).cast<String, dynamic>();
      for (final p in positions) {
        if (videos[p] == null) continue;
        final c = VideoPlayerController.networkUrl(Uri.parse(client.incidentVideoUrl(widget.id, p)));
        _players[p] = c;
        unawaited(c.initialize().then((_) => mounted ? setState(() {}) : null));
      }
      if (mounted) setState(() => _inc = inc);
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    }
  }

  @override
  void dispose() {
    for (final c in _players.values) {
      c.dispose();
    }
    super.dispose();
  }

  bool get _playing => _players.values.any((c) => c.value.isPlaying);

  /// Play or pause all four videos.
  void _playPause() {
    final play = !_playing;
    for (final c in _players.values) {
      play ? c.play() : c.pause();
    }
    setState(() {});
  }

  /// Jump all four videos to a time.
  void _seek(num seconds) {
    for (final c in _players.values) {
      c.seekTo(Duration(milliseconds: (seconds * 1000).round()));
    }
  }

  /// Delete the incident (DELETE /api/incidents/{id}).
  Future<void> _delete() async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('Delete this incident?'),
        content: const Text('Its videos are deleted too. This cannot be undone.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('Delete')),
        ],
      ),
    );
    if (yes != true || !mounted) return;
    if (await guard(context, () => client.deleteIncident(widget.id)) && mounted) Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final inc = _inc;
    return Scaffold(
      body: SafeArea(
        child: inc == null
            ? Center(child: _error != null ? Text(_error!) : const CircularProgressIndicator())
            : ListView(
                padding: const EdgeInsets.only(bottom: 24),
                children: [
                  PageHeader(
                    title: causeText[inc['cause']] ?? 'Incident',
                    action: IconButton(onPressed: _delete, icon: const Icon(Icons.delete_outline)),
                  ),
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 16),
                    child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                      Text('${formatWhen(inc['happened_at'] as String)} · ${_players.length} cameras · ${inc['length_s']} s',
                          style: const TextStyle(color: Colors.black54)),
                      const SizedBox(height: 8),
                      Row(children: [
                        for (final p in positions)
                          Expanded(
                            child: Padding(
                              padding: const EdgeInsets.all(3),
                              child: ClipRRect(
                                borderRadius: BorderRadius.circular(10),
                                child: AspectRatio(
                                  aspectRatio: 16 / 9,
                                  child: ColoredBox(
                                    color: Colors.black,
                                    child: Stack(fit: StackFit.expand, children: [
                                      if (_players[p]?.value.isInitialized == true)
                                        FittedBox(
                                          fit: BoxFit.cover,
                                          child: SizedBox(
                                            width: _players[p]!.value.size.width,
                                            height: _players[p]!.value.size.height,
                                            child: VideoPlayer(_players[p]!),
                                          ),
                                        ),
                                      Positioned(
                                        left: 6,
                                        top: 4,
                                        child: Text(cameraNames[p]!,
                                            style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
                                      ),
                                    ]),
                                  ),
                                ),
                              ),
                            ),
                          ),
                      ]),
                      const SizedBox(height: 8),
                      Row(children: [
                        FilledButton.icon(
                          onPressed: _players.isEmpty ? null : _playPause,
                          icon: Icon(_playing ? Icons.pause : Icons.play_arrow),
                          label: Text(_playing ? 'Pause' : 'Play all'),
                        ),
                        const SizedBox(width: 12),
                        if (_players['front'] != null)
                          Expanded(child: VideoProgressIndicator(_players['front']!, allowScrubbing: true)),
                      ]),
                      SectionCard(title: 'Warnings before it', children: [
                        if ((inc['warnings'] as List).isEmpty) const Text('No warnings in these 90 seconds.'),
                        for (final w in (inc['warnings'] as List).cast<Map<String, dynamic>>())
                          ListTile(
                            contentPadding: EdgeInsets.zero,
                            dense: true,
                            leading: TextButton(
                              onPressed: () => _seek(w['time_in_video_s'] as num),
                              child: Text(clock(w['time_in_video_s'] as num)),
                            ),
                            title: Text(w['message'] as String,
                                style: TextStyle(
                                    fontWeight: FontWeight.w700,
                                    color: w['colour'] == 'orange' ? const Color(0xFFC2410C) : null)),
                            subtitle: Text([
                              cameraNames[w['camera']] ?? '${w['camera']}',
                              if (w['distance_m'] != null) '${w['distance_m']} m',
                              if (w['was_spoken'] == true) 'spoken',
                            ].join(' · ')),
                          ),
                      ]),
                    ]),
                  ),
                ],
              ),
      ),
    );
  }
}
