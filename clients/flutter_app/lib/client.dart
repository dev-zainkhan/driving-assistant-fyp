// WebSocket + REST client for the Driving Assistant server, with auto reconnect.
// Same job as clients/shared/src/client.js (the React / Next.js client).
import 'dart:async';
import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:web_socket_channel/web_socket_channel.dart';

import 'protocol.dart';

/// The server address as http://host:port, whatever the user typed.
String normaliseBaseUrl(String base) {
  var b = base.trim().replaceAll(RegExp(r'/+$'), '');
  if (!RegExp(r'^https?://', caseSensitive: false).hasMatch(b)) b = 'http://$b';
  return b;
}

/// The server's video processing page when the typed address ends with /camera, else null.
/// "192.168.1.2:8000/camera" -> "http://192.168.1.2:8000/camera/" (videos given there are checked
/// fully on the server first, then shown; docs/protocol.md section 9). Same as clients/shared.
String? processingPageUrl(String address) {
  final a = address.trim().replaceAll(RegExp(r'/+$'), '');
  final cam = RegExp(r'/camera$', caseSensitive: false);
  if (!cam.hasMatch(a)) return null;
  final host = a.replaceFirst(cam, '');
  return host.isEmpty ? null : '${normaliseBaseUrl(host)}/camera/';
}

/// An error answer of the server (code and message).
class ApiError implements Exception {
  ApiError(this.message);
  final String message;
  @override
  String toString() => message;
}

/// Keeps one connection to the server. Widgets listen to it (ChangeNotifier) for state
/// changes; pictures and boxes come through [frames] and [overlays] so they do not rebuild
/// the whole screen 30 times a second.
class DaClient extends ChangeNotifier {
  DaClient(String base) : baseUrl = normaliseBaseUrl(base);

  final String baseUrl;
  static const _backoffMs = [1000, 2000, 4000, 5000];

  String connection = 'idle'; // idle | connecting | open | reconnecting | closed
  final Map<String, String> cameras = {for (final p in positions) p: 'offline'};
  final Map<String, CameraWarning> warnings = {for (final p in positions) p: const CameraWarning()};
  Map<String, dynamic>? settings;
  Map<String, dynamic>? stats;
  /// camera -> {state, video_url, progress, name}: the processed video it plays (2026-12-13).
  Map<String, dynamic> playlist = {};

  final _frames = StreamController<ViewerFrame>.broadcast();
  final _overlays = StreamController<CameraOverlay>.broadcast();
  final _incidents = StreamController<Map<String, dynamic>>.broadcast();
  final _incidentsDetected = StreamController<Map<String, dynamic>>.broadcast();
  final _boards = StreamController<BoardMessage>.broadcast();
  /// Sign boards read by the server (English or Urdu).
  Stream<BoardMessage> get boards => _boards.stream;
  Stream<ViewerFrame> get frames => _frames.stream;
  Stream<CameraOverlay> get overlays => _overlays.stream;
  Stream<Map<String, dynamic>> get incidents => _incidents.stream;

  /// Sent at once when an incident is to be saved (status saving / queued / dropped);
  /// `incidents` follows when the videos are written (about 3 minutes later).
  Stream<Map<String, dynamic>> get incidentsDetected => _incidentsDetected.stream;

  WebSocketChannel? _ws;
  String _videoMode = 'auto';

  /// Protocol version the server said in `welcome` (this app speaks [protocolVersion]).
  int? serverProtocol;

  /// Which video the server sends: 'auto' (only cameras with a warning, the normal view) or
  /// 'all' (every camera, e.g. while Lane setup shows a camera's picture).
  void setVideoMode(String mode) {
    _videoMode = mode;
    _ws?.sink.add(jsonEncode({'type': 'subscribe', 'video': mode}));
  }

  StreamSubscription? _sub;
  Timer? _retry;
  int _attempt = 0;
  bool _stopped = true;
  bool _disposed = false;

  Uri _wsUri(String path) => Uri.parse(baseUrl.replaceFirst(RegExp(r'^http', caseSensitive: false), 'ws') + path);

  /// Change the connection state and redraw.
  void _setConnection(String s) {
    if (connection == s) return;
    connection = s;
    _notify();
  }

  /// Tell the screens that something changed.
  void _notify() {
    if (!_disposed) notifyListeners();
  }

  // ---------------- WebSocket ----------------
  void connect() {
    _stopped = false;
    _open();
  }

  /// Close the WebSocket for good.
  void close() {
    _stopped = true;
    _retry?.cancel();
    _sub?.cancel();
    _ws?.sink.close();
    _ws = null;
    _setConnection('closed');
  }

  /// Open /ws/viewer and listen to it.
  Future<void> _open() async {
    _setConnection(_attempt == 0 ? 'connecting' : 'reconnecting');
    final ws = WebSocketChannel.connect(_wsUri('/ws/viewer'));
    _ws = ws;
    try {
      await ws.ready;
    } catch (_) {
      _onClosed(ws);
      return;
    }
    if (_ws != ws) return;
    _attempt = 0;
    _setConnection('open');
    ws.sink.add(jsonEncode({'type': 'subscribe', 'video': _videoMode}));
    _sub = ws.stream.listen(_handle, onDone: () => _onClosed(ws), onError: (_) => _onClosed(ws));
  }

  /// The connection dropped: try again after a growing delay.
  void _onClosed(WebSocketChannel ws) {
    if (_ws != ws) return;
    _ws = null;
    for (final p in positions) {
      cameras[p] = 'offline';
    }
    if (_stopped || _disposed) {
      _setConnection('closed');
      return;
    }
    _setConnection('reconnecting');
    final wait = _backoffMs[_attempt.clamp(0, _backoffMs.length - 1)];
    _attempt++;
    _retry = Timer(Duration(milliseconds: wait), _open);
  }

  /// Handle one message from the server (pictures, boxes, warnings, settings, playlist).
  void _handle(dynamic data) {
    if (data is! String) {
      try {
        final bytes = data is Uint8List ? data : Uint8List.fromList(data as List<int>);
        _frames.add(parseViewerFrame(bytes));
      } catch (e) {
        debugPrint('bad frame: $e');
      }
      return;
    }
    final m = parseServerMessage(data);
    if (m == null) return;
    switch (m['type']) {
      case 'welcome':
        serverProtocol = (m['protocol'] as num?)?.toInt();
        if (serverProtocol != protocolVersion) debugPrint('server speaks protocol $serverProtocol, this app $protocolVersion');
        settings = m['settings'] as Map<String, dynamic>?;
        for (final c in (m['cameras'] as List? ?? const [])) {
          cameras[c['position'] as String] = c['status'] as String;
        }
        if (m['playlist'] is Map<String, dynamic>) playlist = m['playlist'] as Map<String, dynamic>;
        _notify();
      case 'playlist': // which processed video file each camera plays
        playlist = (m['cameras'] as Map<String, dynamic>?) ?? {};
        _notify();
      case 'overlay':
        _overlays.add(CameraOverlay.fromJson(m));
      case 'warning_state':
        (m['cameras'] as Map<String, dynamic>).forEach((p, w) {
          warnings[p] = CameraWarning.fromJson(w as Map<String, dynamic>);
        });
        _notify();
      case 'camera_status':
        cameras[m['position'] as String] = m['status'] as String;
        _notify();
      case 'stats':
        stats = m;
        _notify();
      case 'incident':
        _incidents.add(m);
      case 'incident_detected':
        _incidentsDetected.add(m);
      case 'board':
        _boards.add(BoardMessage.fromJson(m));
      case 'settings':
        settings = m['settings'] as Map<String, dynamic>?;
        _notify();
    }
  }

  /// Full address of a processed video (`video_url` in the playlist), or null.
  String? videoUrl(String? path) => path == null ? null : '$baseUrl$path';

  // ---------------- REST ----------------
  Future<dynamic> request(String method, String path, [Object? body]) async {
    final uri = Uri.parse(baseUrl + path);
    final headers = body == null ? null : {'Content-Type': 'application/json'};
    final payload = body == null ? null : jsonEncode(body);
    final http.Response r;
    try {
      r = await switch (method) {
        'GET' => http.get(uri),
        'POST' => http.post(uri, headers: headers, body: payload),
        'PATCH' => http.patch(uri, headers: headers, body: payload),
        'DELETE' => http.delete(uri),
        _ => throw ArgumentError(method),
      }
          .timeout(const Duration(seconds: 10));
    } on TimeoutException {
      throw ApiError('The server did not answer');
    } catch (e) {
      throw ApiError('Cannot reach the server ($e)');
    }
    dynamic json;
    try {
      json = r.body.isEmpty ? null : jsonDecode(r.body);
    } catch (_) {}
    if (r.statusCode >= 400) {
      Object? msg;
      if (json is Map && json['error'] is Map) msg = (json['error'] as Map)['message'];
      throw ApiError((msg ?? '$method $path failed (${r.statusCode})').toString());
    }
    return json;
  }

  Future<Map<String, dynamic>> getHealth() async => await request('GET', '/api/health') as Map<String, dynamic>;
  Future<Map<String, dynamic>> getStatus() async => await request('GET', '/api/status') as Map<String, dynamic>;

  /// Change some settings; the server saves them and tells every app.
  Future<void> patchSettings(Map<String, dynamic> patch) async {
    settings = await request('PATCH', '/api/settings', patch) as Map<String, dynamic>;
    _notify();
  }

  /// POST /api/settings/alerts/reset: alert distances back to the recommended ones.
  Future<void> resetAlerts() async {
    settings = await request('POST', '/api/settings/alerts/reset') as Map<String, dynamic>;
    _notify();
  }

  /// POST /api/settings/advanced/reset: fine-tuning numbers back to their defaults.
  Future<void> resetAdvanced() async {
    settings = await request('POST', '/api/settings/advanced/reset') as Map<String, dynamic>;
    _notify();
  }

  Future<List<dynamic>> getAdvancedSettings() async => await request('GET', '/api/settings/advanced') as List<dynamic>;

  Future<Map<String, dynamic>> listIncidents([int limit = 100]) async =>
      await request('GET', '/api/incidents?limit=$limit') as Map<String, dynamic>;
  Future<Map<String, dynamic>> getIncident(int id) async =>
      await request('GET', '/api/incidents/$id') as Map<String, dynamic>;
  Future<void> deleteIncident(int id) => request('DELETE', '/api/incidents/$id');
  String incidentVideoUrl(int id, String camera) => '$baseUrl/api/incidents/$id/video/$camera';
  String incidentPictureUrl(int id) => '$baseUrl/api/incidents/$id/picture';

  /// Save the last 90 s of every camera as an incident (driver held the screen).
  Future<void> saveIncident([String cause = 'saved_by_driver']) => request('POST', '/api/incidents', {'cause': cause});


  @override
  void dispose() {
    _disposed = true;
    close();
    _frames.close();
    _overlays.close();
    _incidents.close();
    _incidentsDetected.close();
    _boards.close();
    super.dispose();
  }
}
