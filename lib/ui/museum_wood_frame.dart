import 'package:flutter/material.dart';

/// Museum-grade dark walnut and fine gilt lip. Geometry is deliberately
/// constant, so a painting with a measured pixel aspect fills every interior
/// edge without letterboxing. Everything remains crisp first-party vector art.
class MuseumWoodFrame extends StatelessWidget {
  const MuseumWoodFrame({super.key, required this.child});

  /// Layout inset on both sides: outer border 2, walnut padding 14,
  /// inner relief padding 2 => 2 * (2 + 14 + 2) = 36 logical pixels.
  /// The inner DecoratedBox border is painted, not additional padding.
  static const double totalInlay = 36.0;
  final Widget child;

  @override
  Widget build(BuildContext context) => Container(
    key: const Key('artdrift-museum-wood-frame'),
    decoration: BoxDecoration(
      gradient: const LinearGradient(
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
        stops: [0, .13, .30, .51, .71, .89, 1],
        colors: [
          Color(0xFF2C1A10), Color(0xFF9B774B), Color(0xFF634024),
          Color(0xFF332115), Color(0xFF422B1B), Color(0xFF9D7140),
          Color(0xFF25170F),
        ],
      ),
      border: Border.all(color: const Color(0xFFCEAD78), width: 2),
      boxShadow: const [
        BoxShadow(color: Color(0xA8000000), blurRadius: 19,
            spreadRadius: 1, offset: Offset(0, 7)),
        BoxShadow(color: Color(0x382B1A0F), blurRadius: 3,
            offset: Offset(0, 2)),
      ],
    ),
    child: CustomPaint(
      foregroundPainter: const _MuseumWalnutEngraving(),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: DecoratedBox(
          decoration: BoxDecoration(
            color: const Color(0xFF15120F),
            border: Border.all(color: const Color(0xFFC6A56D), width: 1.5),
          ),
          child: Padding(
            padding: const EdgeInsets.all(2),
            child: ClipRect(child: child),
          ),
        ),
      ),
    ),
  );
}

/// Subtle carved fillets and corner motifs, not a blurred bitmap texture.
/// Decorations stay exclusively on the wood, never over the artwork.
class _MuseumWalnutEngraving extends CustomPainter {
  const _MuseumWalnutEngraving();

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width, h = size.height;
    if (w < 54 || h < 54) return;

    final hairline = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = .65;
    void stroke(double inset, Color color, {double thickness = .65}) {
      hairline.color = color;
      hairline.strokeWidth = thickness;
      canvas.drawRect(
        Rect.fromLTWH(inset, inset, w - inset * 2, h - inset * 2),
        hairline,
      );
    }

    // Distinct outer bevel, engraved shadow and restrained inner gilding.
    stroke(2.4, const Color(0xCCF0D4A0), thickness: .85);
    stroke(4.5, const Color(0xBA180C08), thickness: 1.5);
    stroke(7.5, const Color(0xBBD8AA70), thickness: .75);
    stroke(10.3, const Color(0x7A1C100B), thickness: 1.15);
    stroke(12.4, const Color(0xB5CFA779), thickness: .6);

    final upperLight = Paint()
      ..color = const Color(0x75F7D6A0)
      ..strokeWidth = .7
      ..style = PaintingStyle.stroke;
    final lowerShade = Paint()
      ..color = const Color(0xA91A0E08)
      ..strokeWidth = 1.1
      ..style = PaintingStyle.stroke;
    canvas.drawLine(const Offset(16, 15), Offset(w - 16, 15), upperLight);
    canvas.drawLine(Offset(15, h - 15), Offset(w - 15, h - 15), lowerShade);

    final ornament = Paint()
      ..color = const Color(0xD5E4BC7B)
      ..strokeWidth = .8
      ..strokeCap = StrokeCap.round
      ..style = PaintingStyle.stroke;

    void corner(double x, double y, double xScale, double yScale) {
      canvas.save();
      canvas.translate(x, y);
      canvas.scale(xScale, yScale);
      final carving = Path()
        ..moveTo(3.5, 28)
        ..cubicTo(5.5, 16, 13, 8, 29, 4)
        ..moveTo(5.5, 21)
        ..quadraticBezierTo(10, 12, 19, 9.5)
        ..moveTo(10, 12)
        ..quadraticBezierTo(15, 11, 17, 15);
      canvas.drawPath(carving, ornament);
      canvas.drawCircle(const Offset(7.5, 7.5), 1.25,
        Paint()..color = const Color(0xFFEACD99));
      canvas.restore();
    }

    corner(0, 0, 1, 1);
    corner(w, 0, -1, 1);
    corner(0, h, 1, -1);
    corner(w, h, -1, -1);
  }

  @override
  bool shouldRepaint(covariant _MuseumWalnutEngraving old) => false;
}
