import 'package:flutter/material.dart';

import '../theme.dart';

/// Yellow (caution) or orange (danger) pill with the warning text, e.g. "Car ahead, 12 m".
/// Narrow side slots show only the object name ("Car").
class WarningPill extends StatelessWidget {
  const WarningPill({super.key, required this.level, required this.text, this.compact = false});
  final String level;
  final String text;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final shown = compact ? text.split(' ').first : text;
    return Container(
      padding: EdgeInsets.symmetric(horizontal: compact ? 8 : 12, vertical: compact ? 4 : 6),
      decoration: BoxDecoration(color: levelColor(level), borderRadius: BorderRadius.circular(999)),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.warning_rounded, size: compact ? 13 : 17, color: const Color(0xFF1A1206)),
          const SizedBox(width: 4),
          Flexible(
            child: Text(
              shown,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                color: const Color(0xFF1A1206),
                fontWeight: FontWeight.w800,
                fontSize: compact ? 12 : 16,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
