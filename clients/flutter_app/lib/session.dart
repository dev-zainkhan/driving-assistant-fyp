import 'package:shared_preferences/shared_preferences.dart';

import 'client.dart';
import 'voice.dart';

const String kServerKey = 'da.server';
const String kSetupDoneKey = 'da.setupDone';

/// One driving session: the server connection and the voice. Created when the driver
/// presses Start, closed by "Stop and change server".
class Session {
  Session(String server)
      : client = DaClient(server),
        voice = Voice();

  final DaClient client;
  final Voice voice;

  void start() => client.connect();

  void dispose() {
    client.dispose();
    voice.dispose();
  }
}

Future<String> savedServer() async {
  final prefs = await SharedPreferences.getInstance();
  // localhost works over USB with `adb reverse tcp:8000 tcp:8000`; on Wi-Fi use the laptop IP.
  return prefs.getString(kServerKey) ?? 'localhost:8000';
}

Future<void> rememberServer(String server) async {
  final prefs = await SharedPreferences.getInstance();
  await prefs.setString(kServerKey, server);
}

Future<bool> setupDone() async {
  final prefs = await SharedPreferences.getInstance();
  return prefs.getBool(kSetupDoneKey) ?? false;
}

Future<void> markSetupDone() async {
  final prefs = await SharedPreferences.getInstance();
  await prefs.setBool(kSetupDoneKey, true);
}
