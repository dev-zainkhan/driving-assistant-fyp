// Settings > Lane setup (2026-12-09): the camera's real horizon (horizon_y) and the phone's
// height above the road (camera_height_m). The server uses both for the distance to potholes and
// speed breakers. Drag the orange line on the live picture, or use the slider. Until it is set
// the server uses 0.45. (The own-lane area is set in the React app.)
import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';

import '../client.dart';
import '../widgets/common.dart';

const defaultHorizonY = 0.45;
const defaultCameraH = 1.3;
const _cameras = {'front': 'Front', 'back': 'Back', 'left': 'Left', 'right': 'Right'};

/// Lane setup: drag the own-lane corners on a camera picture.
class LaneSetupScreen extends StatefulWidget {
  const LaneSetupScreen({super.key, required this.client});
  final DaClient client;

  @override
  State<LaneSetupScreen> createState() => _LaneSetupScreenState();
}

/// Keeps the corners while dragging.
class _LaneSetupScreenState extends State<LaneSetupScreen> {
  String _camera = 'front';
  late double _horizonY;
  late double _cameraH;
  Uint8List? _jpeg;
  StreamSubscription? _frameSub;
  bool _saved = false;

  @override
  void initState() {
    super.initState();
    _load();
    widget.client.setVideoMode('all');
    _frameSub = widget.client.frames.listen((f) {
      if (f.camera == _camera && mounted) setState(() => _jpeg = f.jpeg);
    });
  }

  /// Start from the saved lane of this camera.
  void _load() {
    final s = widget.client.settings;
    _horizonY = ((s?['horizon_y'] as Map?)?[_camera] as num?)?.toDouble() ?? defaultHorizonY;
    _cameraH = (s?['camera_height_m'] as num?)?.toDouble() ?? defaultCameraH;
    _saved = false;
  }

  @override
  void dispose() {
    _frameSub?.cancel();
    widget.client.setVideoMode('auto');
    super.dispose();
  }

  /// Move the nearest corner to the finger.
  void _drag(Offset at, Size size) {
    final y = (at.dy / size.height).clamp(0.05, 0.95);
    setState(() {
      _horizonY = (y * 200).round() / 200;
      _saved = false;
    });
  }

  /// Save the lane with PATCH /api/settings.
  Future<void> _save() async {
    final ok = await guard(context, () => widget.client.patchSettings({
          'horizon_y': {_camera: _horizonY},
          'camera_height_m': _cameraH,
        }));
    if (ok && mounted) setState(() => _saved = true);
  }

  @override
  Widget build(BuildContext context) {
    final online = widget.client.cameras[_camera] == 'online';
    return Scaffold(
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.only(bottom: 24), children: [
          const PageHeader(title: 'Lane setup'),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              SegmentedButton<String>(
                segments: [for (final e in _cameras.entries) ButtonSegment(value: e.key, label: Text(e.value))],
                selected: {_camera},
                onSelectionChanged: (v) => setState(() {
                  _camera = v.first;
                  _jpeg = null;
                  _load();
                }),
              ),
              const SizedBox(height: 12),
              AspectRatio(
                aspectRatio: 16 / 9,
                child: LayoutBuilder(builder: (context, box) {
                  final size = Size(box.maxWidth, box.maxHeight);
                  return GestureDetector(
                    onTapDown: (d) => _drag(d.localPosition, size),
                    onVerticalDragUpdate: (d) => _drag(d.localPosition, size),
                    child: Stack(fit: StackFit.expand, children: [
                      Container(color: const Color(0xFF111111)),
                      if (_jpeg != null) Image.memory(_jpeg!, fit: BoxFit.fill, gaplessPlayback: true),
                      CustomPaint(painter: HorizonPainter(_horizonY)),
                      if (!online)
                        Center(
                          child: Text('The $_camera camera is not connected: start it to see its picture.',
                              style: const TextStyle(color: Colors.white70)),
                        ),
                    ]),
                  );
                }),
              ),
              const SizedBox(height: 6),
              const Text('Orange line: the real horizon, where a flat road would meet the sky. Drag it.',
                  style: TextStyle(color: Colors.black54)),
              const SizedBox(height: 12),
              SectionCard(title: 'Distance', icon: Icons.straighten, children: [
                Row(children: [
                  const Text('Distance horizon', style: TextStyle(fontWeight: FontWeight.w700)),
                  const Spacer(),
                  Text('${(_horizonY * 100).round()}%'),
                ]),
                Slider(
                  value: _horizonY,
                  min: 0.05,
                  max: 0.95,
                  divisions: 180,
                  onChanged: (v) => setState(() {
                    _horizonY = v;
                    _saved = false;
                  }),
                ),
                Row(children: [
                  const Text('Camera height', style: TextStyle(fontWeight: FontWeight.w700)),
                  const Spacer(),
                  Text('${_cameraH.toStringAsFixed(1)} m'),
                ]),
                Slider(
                  value: _cameraH,
                  min: 0.5,
                  max: 3,
                  divisions: 25,
                  onChanged: (v) => setState(() {
                    _cameraH = double.parse(v.toStringAsFixed(1));
                    _saved = false;
                  }),
                ),
                const Text('Phone height above the road (all cameras). Measure it on the car.',
                    style: TextStyle(color: Colors.black54)),
                const SizedBox(height: 8),
                Row(children: [
                  FilledButton.icon(onPressed: _save, icon: const Icon(Icons.check), label: const Text('Save')),
                  const SizedBox(width: 8),
                  OutlinedButton.icon(
                    onPressed: () => setState(() {
                      _horizonY = defaultHorizonY;
                      _cameraH = defaultCameraH;
                      _saved = false;
                    }),
                    icon: const Icon(Icons.restart_alt),
                    label: const Text('Default'),
                  ),
                ]),
                if (_saved)
                  const Padding(
                    padding: EdgeInsets.only(top: 8),
                    child: Text('Saved. Distances use the new horizon now.', style: TextStyle(color: Colors.green)),
                  ),
              ]),
            ]),
          ),
        ]),
      ),
    );
  }
}

/// The orange horizon line across the picture.
class HorizonPainter extends CustomPainter {
  HorizonPainter(this.y);
  final double y;

  @override
  void paint(Canvas canvas, Size size) {
    final p = Paint()
      ..color = const Color(0xF2F97316)
      ..strokeWidth = 3;
    canvas.drawLine(Offset(0, y * size.height), Offset(size.width, y * size.height), p);
    final tp = TextPainter(
      text: const TextSpan(
          text: 'Distance horizon', style: TextStyle(color: Color(0xF2F97316), fontWeight: FontWeight.bold)),
      textDirection: TextDirection.ltr,
    )..layout();
    tp.paint(canvas, Offset(10, y * size.height - tp.height - 4));
  }

  @override
  bool shouldRepaint(HorizonPainter old) => old.y != y;
}
