// A camera slot's processed video (boxes, warnings and sound made on the laptop, 2026-12-13).
// The WHOLE file is downloaded once into the phone's temporary folder, then played from there in
// a loop, so a slow Wi-Fi does not make it stutter (no picture-by-picture streaming).

import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:video_player/video_player.dart';

/// url -> the downloaded file (each processed video is fetched once per app run).
final Map<String, Future<File>> _downloads = {};

/// Download a processed video once into the app's cache folder.
Future<File> _download(String url, void Function(double) onProgress) {
  return _downloads.putIfAbsent(url, () async {
    final dir = Directory('${Directory.systemTemp.path}/processed'); // the app's cache folder on Android
    await dir.create(recursive: true);
    final name = Uri.parse(url).pathSegments.last;
    final file = File('${dir.path}/$name');
    if (await file.exists() && await file.length() > 0) return file;
    final part = File('${file.path}.part');
    final client = http.Client();
    try {
      final r = await client.send(http.Request('GET', Uri.parse(url)));
      if (r.statusCode != 200) throw HttpException('server said ${r.statusCode}');
      final total = r.contentLength ?? 0;
      final sink = part.openWrite();
      var got = 0;
      await for (final chunk in r.stream) {
        sink.add(chunk);
        got += chunk.length;
        if (total > 0) onProgress(got / total);
      }
      await sink.close();
      return await part.rename(file.path);
    } catch (e) {
      _downloads.remove(url); // try again next time
      rethrow;
    } finally {
      client.close();
    }
  });
}

/// A slot's processed video, looping.
class ProcessedVideo extends StatefulWidget {
  const ProcessedVideo({super.key, required this.url});
  final String url;

  @override
  State<ProcessedVideo> createState() => _ProcessedVideoState();
}

/// Downloads the file, then plays it.
class _ProcessedVideoState extends State<ProcessedVideo> {
  VideoPlayerController? _player;
  double _progress = 0;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void didUpdateWidget(ProcessedVideo old) {
    super.didUpdateWidget(old);
    if (old.url != widget.url) _load();
  }

  /// Download and start the video (again when the url changes).
  Future<void> _load() async {
    final url = widget.url;
    final old = _player;
    setState(() {
      _player = null;
      _progress = 0;
      _error = null;
    });
    await old?.dispose();
    try {
      final file = await _download(url, (p) {
        if (mounted && url == widget.url) setState(() => _progress = p);
      });
      if (!mounted || url != widget.url) return;
      final c = VideoPlayerController.file(file, videoPlayerOptions: VideoPlayerOptions(mixWithOthers: true));
      await c.initialize();
      await c.setLooping(true);
      if (!mounted || url != widget.url) {
        await c.dispose();
        return;
      }
      setState(() => _player = c);
      await c.play();
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    }
  }

  @override
  void dispose() {
    _player?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = _player;
    if (c == null || !c.value.isInitialized) {
      return Center(
        child: _Tag(_error != null ? 'Video not loaded' : 'Getting the video… ${(_progress * 100).round()}%'),
      );
    }
    // cover the slot, like the pictures do
    return FittedBox(
      fit: BoxFit.cover,
      clipBehavior: Clip.hardEdge,
      child: SizedBox(width: c.value.size.width, height: c.value.size.height, child: VideoPlayer(c)),
    );
  }
}

/// A small label in the middle of the slot.
class _Tag extends StatelessWidget {
  const _Tag(this.text);
  final String text;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
        decoration: BoxDecoration(color: const Color(0xD91E293B), borderRadius: BorderRadius.circular(999)),
        child: Text(text, style: const TextStyle(color: Color(0xFFE5E7EB), fontSize: 12)),
      );
}

/// What a slot shows while its chosen video is being prepared on the laptop.
String? preparingText(Map<String, dynamic>? v) {
  if (v == null) return null;
  const words = {
    'waiting': 'Video waiting…',
    'queued': 'Video waiting to be checked…',
    'running': 'Checking the video on the laptop…',
    'making_video': 'Making the processed video…',
    'starting': 'Starting…',
    'failed': 'This video could not be processed',
  };
  final text = words[v['state']];
  if (text == null) return null;
  final pct = ((v['progress'] as num?) ?? 0) * 100;
  return v['state'] == 'running' || v['state'] == 'making_video' ? '$text ${pct.round()}%' : text;
}

/// A small label in the middle of a slot.
Widget preparingTag(String text) => Center(child: _Tag(text));
