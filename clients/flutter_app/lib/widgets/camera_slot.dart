// One fixed camera slot: draws the newest JPEG (object-fit: cover) and the boxes of the newest
// overlay. Side and back slots stay fully black unless their camera warns.
import 'dart:async';
import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';

import '../client.dart';
import '../protocol.dart';
import '../theme.dart';
import 'processed_video.dart';
import 'warning_pill.dart';

/// Source rectangle so the picture covers the slot; focusY keeps that height in view.
Rect coverCrop(double srcW, double srcH, double dstW, double dstH, double focusY) {
  final srcRatio = srcW / srcH;
  final dstRatio = dstW / dstH;
  if (srcRatio > dstRatio) {
    final sw = srcH * dstRatio;
    return Rect.fromLTWH((srcW - sw) / 2, 0, sw, srcH);
  }
  final sh = srcW / dstRatio;
  final sy = math.min(srcH - sh, math.max(0.0, focusY * srcH - sh / 2));
  return Rect.fromLTWH(0, sy, srcW, sh);
}

/// What the painter needs; changed in place and repainted through [SlotPicture.repaint].
class SlotPicture {
  ui.Image? image;
  List<DetectedObject> objects = const [];
  List<List<double>> zones = const [];
  List<List<List<double>>> road = const [];
  bool showRoad = true;
  final repaint = ValueNotifier<int>(0);
  void changed() => repaint.value++;
}

/// One camera slot: its pictures with boxes, or its processed video.
class CameraSlot extends StatefulWidget {
  const CameraSlot({
    super.key,
    required this.client,
    required this.position,
    required this.online,
    required this.warning,
    required this.focusY,
    required this.night,
    this.zones = const [],
    this.showRoad = true,
    this.allCameras = false,
    this.video,
    this.extra,
  });

  final DaClient client;
  final String position;
  final bool online;
  final CameraWarning warning;
  final double focusY;
  final bool night;
  final List<List<double>> zones; // lane polygons to outline (debug view), flattened [x,y,x,y...]
  final bool showRoad; // draw the road area found by the road model (settings.show_road)
  final bool allCameras; // show the picture all the time (settings.show_all_cameras)
  final Map<String, dynamic>? video; // this camera's processed video {state, url, progress} (playlist)
  final Widget? extra; // e.g. the red light / sign board banner on the front slot

  @override
  State<CameraSlot> createState() => _CameraSlotState();
}

/// Decodes the newest picture and keeps its boxes.
class _CameraSlotState extends State<CameraSlot> {
  final SlotPicture _pic = SlotPicture();
  StreamSubscription? _frameSub;
  StreamSubscription? _overlaySub;
  bool _decoding = false;
  Uint8List? _waiting; // newest JPEG that arrived while decoding: newest wins, no queue

  @override
  void initState() {
    super.initState();
    _pic.showRoad = widget.showRoad;
    _frameSub = widget.client.frames.where((f) => f.camera == widget.position).listen((f) {
      if (_decoding) {
        _waiting = f.jpeg;
      } else {
        _decode(f.jpeg);
      }
    });
    _overlaySub = widget.client.overlays.where((o) => o.camera == widget.position).listen((o) {
      _pic.objects = o.objects;
      _pic.road = o.road;
      _pic.changed();
    });
  }

  /// Turn a JPEG into a picture to draw (newest only).
  Future<void> _decode(Uint8List jpeg) async {
    _decoding = true;
    try {
      final codec = await ui.instantiateImageCodec(jpeg);
      final frame = await codec.getNextFrame();
      codec.dispose();
      if (!mounted) {
        frame.image.dispose();
        return;
      }
      _pic.image?.dispose();
      _pic.image = frame.image;
      _pic.changed();
    } catch (_) {
      // broken picture: skip it
    } finally {
      _decoding = false;
      final next = _waiting;
      _waiting = null;
      if (next != null && mounted) _decode(next);
    }
  }

  @override
  void didUpdateWidget(CameraSlot old) {
    super.didUpdateWidget(old);
    if (!widget.online && old.online) {
      _pic.image?.dispose();
      _pic.image = null;
      _pic.objects = const [];
      _pic.road = const [];
    }
    _pic.zones = widget.zones;
    _pic.showRoad = widget.showRoad;
    _pic.changed();
  }

  @override
  void dispose() {
    _frameSub?.cancel();
    _overlaySub?.cancel();
    _pic.image?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final videoUrl = widget.video?['url'] as String?;
    final preparing = videoUrl == null ? preparingText(widget.video) : null;
    final show = videoUrl == null && widget.online && slotShowsVideo(widget.position, widget.warning, widget.allCameras);
    final w = widget.warning;
    final side = widget.position == 'left' || widget.position == 'right';
    return ClipRRect(
      borderRadius: BorderRadius.circular(12),
      child: DecoratedBox(
        decoration: const BoxDecoration(color: Colors.black),
        child: Stack(
          fit: StackFit.expand,
          children: [
            if (show)
              RepaintBoundary(
                child: CustomPaint(
                  painter: _SlotPainter(_pic, widget.focusY, widget.night),
                ),
              ),
            if (videoUrl != null) ProcessedVideo(url: videoUrl),
            if (preparing != null) preparingTag(preparing),
            Positioned(left: 8, bottom: 8, child: _Badge(widget.position, live: widget.online || videoUrl != null)),
            if (!widget.online && widget.video == null)
              const Center(
                child: Text('offline', style: TextStyle(color: Colors.white38, fontSize: 13, letterSpacing: 1)),
              ),
            if (widget.night && show)
              const Positioned(
                right: 8,
                bottom: 8,
                child: Text('Night vision', style: TextStyle(color: Colors.white70, fontSize: 11)),
              ),
            if (show && widget.extra != null) Positioned(top: 8, left: 0, right: 0, child: Center(child: widget.extra!)),
            if (show && w.isActive && widget.extra == null)
              Positioned(
                top: 8,
                left: side ? 0 : 8,
                right: side ? 0 : null,
                child: Align(
                  alignment: side ? Alignment.topCenter : Alignment.topLeft,
                  child: WarningPill(level: w.level, text: w.text, compact: side),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// The camera letter (F, B, L, R).
class _Badge extends StatelessWidget {
  const _Badge(this.position, {required this.live});
  final String position;
  final bool live;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 26,
      height: 26,
      alignment: Alignment.center,
      decoration: BoxDecoration(color: Colors.black54, shape: BoxShape.circle, border: Border.all(color: Colors.white24)),
      child: Text(badges[position]!, style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w700)),
    );
  }
}

/// Draws the picture (cover), road area and boxes.
class _SlotPainter extends CustomPainter {
  _SlotPainter(this.pic, this.focusY, this.night) : super(repaint: pic.repaint);
  final SlotPicture pic;
  final double focusY;
  final bool night;

  static const _nightMatrix = <double>[
    1.8, 0, 0, 0, 10, //
    0, 1.8, 0, 0, 10,
    0, 0, 1.8, 0, 10,
    0, 0, 0, 1, 0,
  ];

  @override
  void paint(Canvas canvas, Size size) {
    canvas.drawRect(Offset.zero & size, Paint()..color = Colors.black);
    final img = pic.image;
    if (img == null) return;
    final srcW = img.width.toDouble(), srcH = img.height.toDouble();
    final crop = coverCrop(srcW, srcH, size.width, size.height, focusY);
    final paint = Paint()..filterQuality = FilterQuality.low;
    if (night) paint.colorFilter = const ColorFilter.matrix(_nightMatrix);
    canvas.drawImageRect(img, crop, Offset.zero & size, paint);

    final kx = size.width / crop.width, ky = size.height / crop.height;
    Offset map(double x, double y) => Offset((x * srcW - crop.left) * kx, (y * srcH - crop.top) * ky);

    if (pic.showRoad && pic.road.isNotEmpty) {
      // The road area: light green with a green edge, through the same crop as the picture.
      final path = Path()..fillType = PathFillType.evenOdd;
      for (final poly in pic.road) {
        if (poly.length < 3) continue;
        final first = map(poly[0][0], poly[0][1]);
        path.moveTo(first.dx, first.dy);
        for (final p in poly.skip(1)) {
          final q = map(p[0], p[1]);
          path.lineTo(q.dx, q.dy);
        }
        path.close();
      }
      canvas.drawPath(path, Paint()..color = const Color(0x3822C55E));
      canvas.drawPath(
        path,
        Paint()
          ..color = const Color(0xD922C55E)
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2,
      );
    }

    for (final z in pic.zones) {
      if (z.length < 6) continue;
      final path = Path()..moveTo(map(z[0], z[1]).dx, map(z[0], z[1]).dy);
      for (var i = 2; i + 1 < z.length; i += 2) {
        final p = map(z[i], z[i + 1]);
        path.lineTo(p.dx, p.dy);
      }
      path.close();
      canvas.drawPath(path, Paint()..color = const Color(0x1F3B82F6));
      canvas.drawPath(
        path,
        Paint()
          ..color = const Color(0xE63B82F6)
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2,
      );
    }

    // Boxes; text only on signs and boards (and on everything in the night view).
    const order = {'none': 0, 'info': 1, 'caution': 2, 'danger': 3};
    final objs = [...pic.objects]..sort((a, b) => (order[a.level] ?? 0) - (order[b.level] ?? 0));
    final thick = night ? 1.6 : 1.0;
    for (final o in objs) {
      if (o.box.length != 4) continue;
      final r = Rect.fromPoints(map(o.box[0], o.box[1]), map(o.box[2], o.box[3]));
      if (!r.overlaps(Offset.zero & size)) continue;
      final color = boxColorFor(o.cls, o.level, o.state, o.near);
      final stroke = Paint()
        ..color = color
        ..style = PaintingStyle.stroke
        ..strokeWidth = levelWidth(o.level) * thick;
      final rr = RRect.fromRectAndRadius(r, const Radius.circular(6));
      if (o.level == 'danger') {
        canvas.drawRRect(
          rr,
          Paint()
            ..color = color.withValues(alpha: 0.6)
            ..style = PaintingStyle.stroke
            ..strokeWidth = 8 * thick
            ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 6),
        );
      }
      canvas.drawRRect(rr, stroke);
      final labelled = night || o.cls == 'sign board' || o.cls == 'road sign';
      if (labelled) {
        final tp = TextPainter(
          text: TextSpan(text: labelFor(o), style: const TextStyle(color: Color(0xFF15191E), fontSize: 12, fontWeight: FontWeight.w700)),
          textDirection: TextDirection.ltr,
          maxLines: 1,
          ellipsis: '…',
        )..layout(maxWidth: math.max(60, size.width * 0.6));
        final top = r.top - tp.height - 6 < 0 ? r.bottom + 2 : r.top - tp.height - 6;
        final bg = Rect.fromLTWH(r.left, top, tp.width + 10, tp.height + 4);
        canvas.drawRRect(RRect.fromRectAndRadius(bg, const Radius.circular(4)), Paint()..color = color);
        tp.paint(canvas, Offset(bg.left + 5, bg.top + 2));
      }
    }
  }

  @override
  bool shouldRepaint(_SlotPainter old) => old.focusY != focusY || old.night != night || old.pic != pic;
}
