import 'dart:async';
import 'dart:convert';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/services/palette_index.dart';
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

  testWidgets('suggested palette opens the filtered canvas on first tap',
      (tester) async {
    const painting = Artwork(id: 91, title: 'Warm study', artist: 'Museum',
        date: '', imageId: '', publicDomain: true);
    final redBin = ((201 >> 3) << 10) | ((90 >> 3) << 5) | (84 >> 3);
    final index = PaletteIndex.fromHistogram(91, {
      painting.catalogKey: [[32768, 1024], [redBin, 1024]],
    });
    await tester.pumpWidget(MaterialApp(
      theme: ThemeData.dark(),
      home: PaletteCanvasScreen(
        artworks: const [painting],
        initialIndex: index,
        onOpen: (_, __) {},
        onOpenAtRect: (_, __, ___) {},
      ),
    ));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('artdrift-palette-create')), findsOneWidget);
    await tester.ensureVisible(
        find.byKey(const ValueKey('artdrift-palette-preset-0')));
    await tester.tap(find.byKey(const ValueKey('artdrift-palette-preset-0')));
    await tester.pump();
    expect(find.byKey(const Key('artdrift-palette-edit')), findsOneWidget);
    expect(find.byKey(const Key('artdrift-palette-create')), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('a saved palette also activates its canvas immediately',
      (tester) async {
    SharedPreferences.setMockInitialValues({
      'artdrift.palette.saved.v1':
          jsonEncode([[0xC95A54, 0xE4A75D, 0xF5D0A1]]),
    });
    const painting = Artwork(id: 92, title: 'Warm study', artist: 'Museum',
        date: '', imageId: '', publicDomain: true);
    final redBin = ((201 >> 3) << 10) | ((90 >> 3) << 5) | (84 >> 3);
    await tester.pumpWidget(MaterialApp(
      home: PaletteCanvasScreen(
        artworks: const [painting],
        initialIndex: PaletteIndex.fromHistogram(92, {
          painting.catalogKey: [[32768, 1024], [redBin, 1024]],
        }),
        onOpen: (_, __) {},
        onOpenAtRect: (_, __, ___) {},
      ),
    ));
    await tester.pumpAndSettle();
    await tester.ensureVisible(
        find.byKey(const ValueKey('artdrift-palette-saved-0')));
    await tester.tap(find.byKey(const ValueKey('artdrift-palette-saved-0')));
    await tester.pump();
    expect(find.byKey(const Key('artdrift-palette-edit')), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('first tap is remembered until pixel index becomes ready',
      (tester) async {
    final pending = Completer<PaletteIndex>();
    const painting = Artwork(id: 93, title: 'Warm study', artist: 'Museum',
        date: '', imageId: '', publicDomain: true);
    final redBin = ((201 >> 3) << 10) | ((90 >> 3) << 5) | (84 >> 3);
    await tester.pumpWidget(MaterialApp(
      home: PaletteCanvasScreen(
        artworks: const [painting],
        indexLoader: (_, __) => pending.future,
        onOpen: (_, __) {},
        onOpenAtRect: (_, __, ___) {},
      ),
    ));
    await tester.pump();
    await tester.ensureVisible(
        find.byKey(const ValueKey('artdrift-palette-preset-0')));
    await tester.tap(find.byKey(const ValueKey('artdrift-palette-preset-0')));
    await tester.pump();
    expect(find.byKey(const Key('artdrift-palette-edit')), findsNothing);
    pending.complete(PaletteIndex.fromHistogram(93, {
      painting.catalogKey: [[32768, 1024], [redBin, 1024]],
    }));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.byKey(const Key('artdrift-palette-edit')), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

}
