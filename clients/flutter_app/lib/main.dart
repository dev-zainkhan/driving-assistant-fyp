// Driving Assistant: Flutter dashboard (Android). Same server, protocol and screens as the
// React and Next.js dashboards (docs/protocol.md). App map (slide 4):
//   Start -> Vision type (first start only) -> System check -> Camera not found? -> Live view
//   Live view -> tap -> Windscreen mirror | Settings -> Detection & alerts | Vision type |
//   System status | Advanced | Backup mode | Saved incidents -> Watch an incident (parked only)
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'screens/start_screen.dart';
import 'theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  // The phone sits in the car on its side, like the slides: landscape only, full screen.
  SystemChrome.setPreferredOrientations([DeviceOrientation.landscapeLeft, DeviceOrientation.landscapeRight]);
  SystemChrome.setEnabledSystemUIMode(SystemUiMode.immersiveSticky);
  runApp(const DrivingAssistantApp());
}

class DrivingAssistantApp extends StatelessWidget {
  const DrivingAssistantApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Driving Assistant',
      debugShowCheckedModeBanner: false,
      theme: buildTheme(),
      home: const StartScreen(),
    );
  }
}
