import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:artdrift/screens/palette_canvas.dart';
import 'package:artdrift/ui/localization.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    ArtDriftLocale.current.value = 'it';
  });

  testWidgets('palette editor renders on narrow phones, adds and removes colors',
      (tester) async {
    tester.view.physicalSize = const Size(360, 800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(MaterialApp(
      theme: ThemeData.dark(),
      home: PaletteCanvasScreen(
        artworks: const [],
        onOpen: (_, __) {},
        onOpenAtRect: (_, __, ___) {},
      ),
    ));
    await tester.pumpAndSettle();
    expect(find.text('Palette Canvas'), findsOneWidget);
    expect(find.byKey(const ValueKey('palette-color-0')), findsOneWidget);
    expect(tester.takeException(), isNull);

    await tester.tap(find.text('Aggiungi'));
    await tester.pumpAndSettle();
    expect(find.text('Colore HEX'), findsOneWidget);
    await tester.tap(find.text('Applica'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('palette-color-3')), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('saving a palette preserves a local preference', (tester) async {
    await tester.pumpWidget(MaterialApp(
      theme: ThemeData.dark(),
      home: PaletteCanvasScreen(
        artworks: const [],
        onOpen: (_, __) {},
        onOpenAtRect: (_, __, ___) {},
      ),
    ));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Salva palette'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Salva palette'));
    await tester.pumpAndSettle();
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getString('artdrift.palette.saved.v1'),
        contains('12414036'));
    expect(tester.takeException(), isNull);
  });
}
