import 'package:flutter/material.dart';

// Colours from the slides (same as LEVEL_COLORS in clients/shared/src/draw.js).
const Color kBlack = Color(0xFF0D0F12);
const Color kCaution = Color(0xFFFACC15);
const Color kDanger = Color(0xFFFB923C);
const Color kInfo = Color(0xFF3B82F6);
const Color kPaper = Color(0xFFF1EEE8);
const Color kPrimary = Color(0xFF1D4ED8);

const Map<String, Color> kLightColors = {'red': Color(0xFFEF4444), 'yellow': Color(0xFFFACC15), 'green': Color(0xFF22C55E)};

const Color kNear = Color(0xFFEF4444); // NEAR_COLOR in clients/shared/src/draw.js

/// Box colour: traffic lights by their lit colour, signs and boards blue, near things red, the
/// rest by level.
Color boxColorFor(String cls, String level, String? state, [bool? near]) {
  if (cls == 'traffic light' && kLightColors.containsKey(state)) return kLightColors[state]!;
  if (cls == 'stop sign' || cls == 'road sign' || cls == 'sign board') return kInfo;
  if (near == true) return kNear;
  return levelColor(level);
}

/// Colour of a warning level (slides).
Color levelColor(String level) => switch (level) {
      'caution' => kCaution,
      'danger' => kDanger,
      'info' => kInfo,
      _ => Colors.white,
    };

/// Box line width of a warning level.
double levelWidth(String level) => switch (level) {
      'danger' => 4,
      'caution' => 3,
      'info' => 3,
      _ => 2,
    };

/// The app's dark theme.
ThemeData buildTheme() {
  final base = ThemeData(
    useMaterial3: true,
    colorScheme: ColorScheme.fromSeed(seedColor: kPrimary, surface: kPaper),
    scaffoldBackgroundColor: kPaper,
  );
  return base.copyWith(
    appBarTheme: const AppBarTheme(backgroundColor: kPaper, elevation: 0, centerTitle: false),
    cardTheme: CardThemeData(
      color: Colors.white,
      elevation: 0,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      margin: const EdgeInsets.symmetric(vertical: 6),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: kPrimary,
        minimumSize: const Size(64, 52),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        textStyle: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
      ),
    ),
  );
}
