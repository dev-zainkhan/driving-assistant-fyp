// Message formats from docs/protocol.md (protocol v1). Same rules as clients/shared/src/protocol.js.
import 'dart:convert';
import 'dart:typed_data';

/// The protocol version this app speaks (docs/protocol.md). Newer servers keep v1 messages.
const int protocolVersion = 1;
const int msgFrame = 1;
const int viewerHeaderSize = 24;

/// Camera positions, in the order used by the binary header (index 0..3).
const List<String> positions = ['front', 'left', 'right', 'back'];

const Map<String, String> badges = {'front': 'F', 'left': 'L', 'right': 'R', 'back': 'B'};
const Map<String, String> cameraNames = {'front': 'Front', 'left': 'Left', 'right': 'Right', 'back': 'Back'};

/// A binary frame that does not follow the protocol.
class ProtocolError implements Exception {
  ProtocolError(this.message);
  final String message;
  @override
  String toString() => 'ProtocolError: $message';
}

/// One picture forwarded by the server (the phone's own JPEG).
class ViewerFrame {
  ViewerFrame(this.camera, this.seq, this.captureTsMs, this.serverTsMs, this.jpeg);
  final String camera;
  final int seq;
  final double captureTsMs;
  final double serverTsMs;
  final Uint8List jpeg;
}

/// Parse the 24-byte viewer header + JPEG (little-endian).
ViewerFrame parseViewerFrame(Uint8List data) {
  if (data.length < viewerHeaderSize) throw ProtocolError('frame shorter than header');
  final bd = ByteData.sublistView(data);
  if (bd.getUint8(0) != protocolVersion || bd.getUint8(1) != msgFrame) {
    throw ProtocolError('bad viewer frame header');
  }
  final idx = bd.getUint8(2);
  if (idx >= positions.length) throw ProtocolError('bad camera index $idx');
  return ViewerFrame(
    positions[idx],
    bd.getUint32(4, Endian.little),
    bd.getFloat64(8, Endian.little),
    bd.getFloat64(16, Endian.little),
    Uint8List.sublistView(data, viewerHeaderSize),
  );
}

/// A JSON text message from the server, or null if it is not one.
Map<String, dynamic>? parseServerMessage(String text) {
  try {
    final m = jsonDecode(text);
    if (m is Map<String, dynamic> && m['type'] is String) return m;
  } catch (_) {}
  return null;
}

/// One detected object of an `overlay` message. Box is [x1, y1, x2, y2] in 0..1.
class DetectedObject {
  DetectedObject({
      required this.cls,
      required this.box,
      required this.level,
      this.distanceM,
      this.state,
      this.label,
      this.text,
      this.trackId,
      this.conf,
      this.near,
      this.predicted = false});
  final String cls;
  final List<double> box;
  final String level; // none | caution | danger | info
  final double? distanceM;
  final String? state; // traffic light colour: red | yellow | green
  final String? label; // road sign name, e.g. "Speed limit 40"
  final String? text; // sign board text read by OCR
  final int? trackId; // same object in the next overlays
  final double? conf;
  final bool predicted; // the box was moved on by the smoother, not detected in this picture
  final bool? near; // closer than its show distance: box drawn red (2026-12-13)

  static DetectedObject fromJson(Map<String, dynamic> j) => DetectedObject(
        cls: j['cls'] as String? ?? '',
        box: (j['box'] as List).map((v) => (v as num).toDouble()).toList(),
        level: j['level'] as String? ?? 'none',
        distanceM: (j['distance_m'] as num?)?.toDouble(),
        state: j['state'] as String?,
        label: j['label'] as String?,
        text: j['text'] as String?,
        trackId: (j['track_id'] as num?)?.toInt(),
        conf: (j['conf'] as num?)?.toDouble(),
        predicted: j['predicted'] == true,
        near: j['near'] as bool?,
      );
}

/// Text drawn on a box: sign boards and road signs always, others only in the night view.
String labelFor(DetectedObject o) {
  if (o.cls == 'sign board' && o.text != null) return o.text!;
  if (o.cls == 'road sign' && o.label != null) return o.label!;
  final base = o.cls == 'traffic light' && o.state != null ? '${o.state} light' : o.cls;
  final name = base.isEmpty ? base : base[0].toUpperCase() + base.substring(1);
  return o.distanceM == null ? name : '$name ${o.distanceM!.round()} m';
}

/// A sign board read by OCR (message `board`).
class BoardMessage {
  BoardMessage(this.text, this.lang, [this.say]);
  final String text;
  final String lang; // en | ur
  final String? say; // phrase to speak, e.g. "No entry" (absent from older servers)
  /// Read a `board` message.
  static BoardMessage fromJson(Map<String, dynamic> m) =>
      BoardMessage(m['text'] as String? ?? '', m['lang'] as String? ?? 'en', m['say'] as String?);

  /// What the voice says: the server's phrase, else the words read.
  String get spoken => (say != null && say!.isNotEmpty) ? say! : text.replaceAll(' · ', ', ');
}

/// Banner on the front view (slides 26-28), the same rules as roadInfoBanner() in the React app.
class InfoBanner {
  const InfoBanner(this.kind, this.title, this.text);
  final String kind; // red | blue
  final String title;
  final String text;
}

/// Lane change check (2026-12-10), the same as laneBanner() in react-web/src/logic.js: red when that
/// side is not clear, blue when it is; only when it is the front camera's first warning.
InfoBanner? laneBanner(CameraWarning? front) {
  final codes = front?.codes ?? const <String>[];
  if (codes.isEmpty) return null;
  final side = codes.first == 'LANE_LEFT' ? 'left' : codes.first == 'LANE_RIGHT' ? 'right' : null;
  if (side == null) return null;
  final arrow = side == 'left' ? '\u2190' : '\u2192';
  return InfoBanner(front!.level == 'danger' ? 'red' : 'blue', front.text, '$arrow Moving into the $side lane');
}

/// The blue or red banner for road info on the front camera (signs, lights).
InfoBanner? roadInfoBanner(CameraWarning? front) {
  final codes = front?.codes ?? const <String>[];
  final lane = laneBanner(front);
  if (lane != null) return lane;
  if (codes.contains('RED_LIGHT')) return const InfoBanner('red', 'Red light · Stop', 'Wait for green');
  if (codes.contains('YELLOW_LIGHT')) return const InfoBanner('red', 'Yellow light', 'Slow down');
  if (codes.isEmpty) return null;
  final m = RegExp(r'(\d+) m$').firstMatch(front!.text);
  if (codes.contains('ROAD_SIGN')) {
    return InfoBanner('blue', front.text, codes.contains('SPEED_BREAKER') ? 'Speed breaker ahead' : 'Road sign');
  }
  if (codes.contains('SPEED_BREAKER')) return InfoBanner('blue', 'Speed breaker', m != null ? '${m[1]} m ahead' : 'Ahead');
  if (codes.contains('STOP_SIGN')) return InfoBanner('blue', 'Stop sign', m != null ? '${m[1]} m ahead' : 'Ahead');
  return null;
}

/// The boxes and warning of one picture (`overlay` message).
class CameraOverlay {
  CameraOverlay(this.camera, this.objects, [this.road = const []]);
  final String camera;
  final List<DetectedObject> objects;
  final List<List<List<double>>> road; // road area polygons from the road model, [[x, y], ...] in 0..1

  static CameraOverlay fromJson(Map<String, dynamic> m) => CameraOverlay(
        m['camera'] as String,
        ((m['objects'] as List?) ?? const [])
            .map((o) => DetectedObject.fromJson(o as Map<String, dynamic>))
            .toList(),
        [
          for (final poly in (m['road'] as List?) ?? const [])
            [for (final p in poly as List) [for (final v in p as List) (v as num).toDouble()]],
        ],
      );
}

/// The warning of one camera (from `warning_state`).
class CameraWarning {
  const CameraWarning({this.level = 'none', this.codes = const [], this.text = ''});
  final String level; // none | caution | danger
  final List<String> codes;
  final String text;

  bool get isActive => level == 'caution' || level == 'danger';

  static CameraWarning fromJson(Map<String, dynamic> j) => CameraWarning(
        level: j['level'] as String? ?? 'none',
        codes: ((j['codes'] as List?) ?? const []).cast<String>(),
        text: j['text'] as String? ?? '',
      );
}

/// Front always shows video; the other slots only while their camera warns (FR-V3).
/// Front always; with the server setting show_all_cameras every camera always; else side and
/// back only while they warn (slides).
bool slotShowsVideo(String position, CameraWarning w, [bool allCameras = false]) =>
    position == 'front' || allCameras || w.isActive;

/// "Left camera not found" / "Left and back cameras not found".
String missingText(List<String> missing) {
  final names = missing.map((p) => cameraNames[p]!).toList();
  if (names.isEmpty) return 'All cameras found';
  if (names.length == 1) return '${names[0]} camera not found';
  final lower = [for (var i = 0; i < names.length; i++) i == 0 ? names[i] : names[i].toLowerCase()];
  return '${lower.sublist(0, lower.length - 1).join(', ')} and ${lower.last} cameras not found';
}

/// Height of the picture to keep in view when a slot cuts off top and bottom (the road lane setting).
double roadFocus(Map<String, dynamic>? settings, String position) {
  final poly = (((settings?['zones'] as Map?)?['${position}_vehicles'] as Map?)?['polygon']) as List?;
  if (poly == null || poly.length != 4) return 0.5;
  final horizon = ((poly[3] as List)[1] as num).toDouble();
  return (horizon + 1) / 2;
}

/// Classes that are vehicles (group "vehicles"). rickshaw: our own model (2026-12-09).
const vehicleClasses = {'car', 'bus', 'truck', 'motorcycle', 'bicycle', 'rickshaw'};

/// Which row of Detection & alerts a class belongs to (same as groupOf in clients/shared).
String groupOfClass(String cls) {
  if (cls == 'person') return 'people';
  if (vehicleClasses.contains(cls)) return 'vehicles';
  if (cls == 'traffic light') return 'traffic_lights';
  if (cls == 'stop sign' || cls == 'road sign') return 'traffic_signs';
  if (cls == 'pothole') return 'potholes';
  if (cls == 'speed breaker') return 'speed_breakers';
  return cls;
}

/// Short text for what the server measured (`peak` of `incident` / `incident_detected`), or ''.
String peakText(String? cause, Map? peak) {
  if (peak == null) return '';
  final decel = peak['decel_mps2'] as num?;
  if (cause == 'sudden_brake' && decel != null) {
    final before = peak['speed_before_kmh'] as num?;
    return 'Slowed ${decel.toStringAsFixed(1)} m/s²${before != null ? ' from ${before.round()} km/h' : ''}';
  }
  final shift = peak['shift'] as num?;
  if (cause == 'hard_jolt' && shift != null) return 'Picture jumped ${(shift * 100).round()}%';
  final g = peak['accel_g'] as num?;
  if (g != null) return '${g.toStringAsFixed(1)} g';
  return '';
}
