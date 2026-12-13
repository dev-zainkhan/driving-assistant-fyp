import 'dart:typed_data';

import 'package:driving_assistant/client.dart' show processingPageUrl;
import 'package:driving_assistant/protocol.dart';
import 'package:driving_assistant/screens/advanced_screen.dart';
import 'package:driving_assistant/screens/lane_setup_screen.dart';
import 'package:driving_assistant/voice.dart';
import 'package:driving_assistant/widgets/camera_slot.dart';
import 'package:flutter_test/flutter_test.dart';

Uint8List fromHex(String hex) =>
    Uint8List.fromList([for (var i = 0; i < hex.length; i += 2) int.parse(hex.substring(i, i + 2), radix: 16)]);

void main() {
  test('an address ending in /camera opens the video processing page', () {
    expect(processingPageUrl('192.168.1.2:8000/camera'), 'http://192.168.1.2:8000/camera/');
    expect(processingPageUrl(' http://192.168.1.2:8000/Camera/ '), 'http://192.168.1.2:8000/camera/');
    expect(processingPageUrl('192.168.1.2:8000'), isNull);
    expect(processingPageUrl('192.168.1.2:8000/cameras'), isNull);
    expect(processingPageUrl('/camera'), isNull);
  });

  test('parses the viewer frame fixture from docs/protocol.md', () {
    final f = parseViewerFrame(fromHex('01010200070000000000000000428f4000000000004c8f404a504547'));
    expect(f.camera, 'right');
    expect(f.seq, 7);
    expect(f.captureTsMs, 1000.25);
    expect(f.serverTsMs, 1001.5);
    expect(String.fromCharCodes(f.jpeg), 'JPEG');
  });

  test('refuses short or wrong frames', () {
    expect(() => parseViewerFrame(Uint8List(10)), throwsA(isA<ProtocolError>()));
    expect(() => parseViewerFrame(fromHex('0201${'00' * 22}')), throwsA(isA<ProtocolError>()));
  });

  test('only the front slot shows video without a warning', () {
    expect(slotShowsVideo('front', const CameraWarning()), isTrue);
    expect(slotShowsVideo('left', const CameraWarning()), isFalse);
    expect(slotShowsVideo('left', const CameraWarning(level: 'caution')), isTrue);
    expect(slotShowsVideo('left', const CameraWarning(), true), isTrue); // show_all_cameras
  });

  test('missing camera sentence', () {
    expect(missingText(['left']), 'Left camera not found');
    expect(missingText(['front', 'left', 'back']), 'Front, left and back cameras not found');
  });

  test('cover crop keeps the road in a wide, short slot', () {
    final r = coverCrop(640, 360, 800, 200, 0.8);
    expect(r.width, 640);
    expect(r.height, closeTo(160, 0.01));
    expect(r.top, closeTo(200, 0.01)); // 0.8 * 360 - 80 = 208, limited to 360 - 160 = 200
  });

  group('calm voice', () {
    const danger = CameraWarning(level: 'danger', codes: ['VEHICLE_AHEAD'], text: 'Car ahead, 6 m');
    const none = CameraWarning();
    final settings = {'voice_gap_s': 4, 'voice_repeat_s': 15};

    test('speaks a new orange warning once, in a calm sentence', () {
      final s = VoiceState();
      expect(nextAnnouncement(s, {'front': danger}, settings, 0), 'Car ahead, 6 metres');
      expect(nextAnnouncement(s, {'front': danger}, settings, 1000), isNull); // still the same warning
    });

    test('does not repeat the same warning within voice_repeat_s', () {
      final s = VoiceState();
      nextAnnouncement(s, {'front': danger}, settings, 0);
      nextAnnouncement(s, {'front': none}, settings, 2000);
      expect(nextAnnouncement(s, {'front': danger}, settings, 5000), isNull);
      nextAnnouncement(s, {'front': none}, settings, 6000);
      expect(nextAnnouncement(s, {'front': danger}, settings, 20000), isNotNull);
    });

    test('never speaks while busy or for yellow', () {
      final s = VoiceState();
      expect(nextAnnouncement(s, {'front': danger}, settings, 0, busy: true), isNull);
      expect(
        nextAnnouncement(VoiceState(), {'left': const CameraWarning(level: 'caution', codes: ['VEHICLE_LEFT'], text: 'Car on left')},
            settings, 0),
        isNull,
      );
    });

    test('side text says "on the left"', () {
      expect(spokenText(const CameraWarning(text: 'Car on left')), 'Car on the left');
    });
  });

  test('advanced numbers stay in range and on the step', () {
    expect(clampToStep(99, 1, 8, 0.5), 8);
    expect(clampToStep(0, 1, 8, 0.5), 1);
    expect(clampToStep(3.3, 1, 8, 0.5), 3.5);
  });

  test('phase 3: overlay road, light colour, sign labels', () {
    final o = CameraOverlay.fromJson({
      'camera': 'front',
      'road': [
        [[0.1, 0.9], [0.5, 0.5], [0.9, 0.9]],
      ],
      'objects': [
        {'cls': 'traffic light', 'box': [0, 0, .1, .2], 'level': 'danger', 'state': 'red'},
        {'cls': 'sign board', 'box': [0, 0, .1, .2], 'level': 'info', 'text': 'Model Town'},
        {'cls': 'road sign', 'box': [0, 0, .1, .2], 'level': 'info', 'label': 'Speed limit 40'},
      ],
    });
    expect(o.road.single.length, 3);
    expect(o.objects[0].state, 'red');
    expect(labelFor(o.objects[0]), 'Red light');
    expect(labelFor(o.objects[1]), 'Model Town');
    expect(labelFor(o.objects[2]), 'Speed limit 40');
    expect(CameraOverlay.fromJson({'camera': 'back', 'road': null, 'objects': []}).road, isEmpty);
  });

  test('phase 3: front banner and voice groups', () {
    expect(roadInfoBanner(const CameraWarning(level: 'danger', codes: ['RED_LIGHT']))!.title, 'Red light · Stop');
    expect(roadInfoBanner(const CameraWarning(level: 'caution', codes: ['SPEED_BREAKER'], text: 'Speed breaker, 20 m'))!.text,
        '20 m ahead');
    expect(roadInfoBanner(const CameraWarning()), isNull);
    expect(groupOfCode('POTHOLE'), 'potholes');
    final st = VoiceState();
    final said = nextAnnouncement(
        st, {'front': const CameraWarning(level: 'caution', codes: ['SPEED_BREAKER'], text: 'Speed breaker, 20 m')}, null, 0);
    expect(said, 'Speed breaker, 20 metres');
  });

  test('lane setup: horizon line repaints only when it moves, default is the server default', () {
    expect(defaultHorizonY, 0.45);
    expect(HorizonPainter(0.45).shouldRepaint(HorizonPainter(0.45)), isFalse);
    expect(HorizonPainter(0.45).shouldRepaint(HorizonPainter(0.5)), isTrue);
  });

  test('peak text says what the server measured', () {
    expect(peakText('sudden_brake', {'decel_mps2': 5.62, 'speed_before_kmh': 40}), 'Slowed 5.6 m/s² from 40 km/h');
    expect(peakText('hard_jolt', {'shift': 0.071}), 'Picture jumped 7%');
    expect(peakText('saved_by_driver', null), '');
  });

  test('overlay objects keep track id, confidence and predicted', () {
    final o = DetectedObject.fromJson({'cls': 'rickshaw', 'box': [0.1, 0.2, 0.3, 0.4], 'track_id': 7, 'conf': 0.8, 'predicted': true});
    expect(o.trackId, 7);
    expect(o.conf, 0.8);
    expect(o.predicted, isTrue);
    expect(groupOfClass(o.cls), 'vehicles');
  });

  test('lane change banner: red when the side is not clear, blue when it is', () {
    final red = roadInfoBanner(const CameraWarning(level: 'danger', codes: ['LANE_LEFT'], text: 'Car on left, stay in lane'))!;
    expect(red.kind, 'red');
    expect(red.text, '\u2190 Moving into the left lane');
    expect(roadInfoBanner(const CameraWarning(level: 'info', codes: ['LANE_RIGHT'], text: 'Moving into right lane, right is clear'))!.kind, 'blue');
    expect(roadInfoBanner(const CameraWarning(level: 'danger', codes: ['RED_LIGHT', 'LANE_LEFT'], text: 'Red light, stop'))!.title, 'Red light · Stop');
  });
}
