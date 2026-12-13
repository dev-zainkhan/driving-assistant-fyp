import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../client.dart' show processingPageUrl;

import '../session.dart';
import '../theme.dart';
import 'setup_screens.dart';

/// Slide 5: Start screen with the server address.
class StartScreen extends StatefulWidget {
  const StartScreen({super.key});

  @override
  State<StartScreen> createState() => _StartScreenState();
}

/// The server box and the Start button.
class _StartScreenState extends State<StartScreen> {
  final _server = TextEditingController();

  @override
  void initState() {
    super.initState();
    savedServer().then((s) => setState(() => _server.text = s));
  }

  /// Check the server and connect; <address>/camera opens the video page in the browser.
  Future<void> _start() async {
    final server = _server.text.trim();
    if (server.isEmpty) return;
    // "<laptop>:8000/camera": give whole videos to the server (checked fully, then shown) in the
    // phone's browser, where choosing video files works.
    final page = processingPageUrl(server);
    if (page != null) {
      final ok = await launchUrl(Uri.parse(page), mode: LaunchMode.externalApplication);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
            content: Text(ok ? 'Opened the video processing page: $page' : 'Could not open $page')));
      }
      return;
    }
    await rememberServer(server);
    final session = Session(server)..start();
    final firstTime = !await setupDone();
    if (!mounted) return;
    Navigator.of(context).pushReplacement(MaterialPageRoute(
      builder: (_) => firstTime ? VisionTypeScreen(session: session, setup: true) : SystemCheckScreen(session: session),
    ));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: kBlack,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 460),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Icon(Icons.directions_car_outlined, size: 56, color: kInfo),
                  const SizedBox(height: 12),
                  const Text('Driving Assistant',
                      textAlign: TextAlign.center,
                      style: TextStyle(color: Colors.white, fontSize: 30, fontWeight: FontWeight.w900)),
                  const SizedBox(height: 24),
                  FilledButton(
                    onPressed: _start,
                    style: FilledButton.styleFrom(backgroundColor: kInfo, minimumSize: const Size.fromHeight(64)),
                    child: const Text('Start Driving Assistant'),
                  ),
                  const SizedBox(height: 18),
                  TextField(
                    controller: _server,
                    style: const TextStyle(color: Colors.white),
                    keyboardType: TextInputType.url,
                    onSubmitted: (_) => _start(),
                    decoration: InputDecoration(
                      labelText: 'Server address',
                      labelStyle: const TextStyle(color: Colors.white54),
                      helperText: 'USB: localhost:8000 (adb reverse) · Wi-Fi: <laptop-ip>:8000 · add /camera to process videos',
                      helperStyle: const TextStyle(color: Colors.white38),
                      filled: true,
                      fillColor: const Color(0xFF1A1D22),
                      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
