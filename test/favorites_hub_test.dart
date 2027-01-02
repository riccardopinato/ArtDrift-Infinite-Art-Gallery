import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/services/favorites.dart';
import 'package:artdrift/screens/favorites_sheet.dart';
import 'package:artdrift/ui/gallery_toolbar.dart';
import 'package:artdrift/ui/localization.dart';

void main() {
  const aic = Artwork(id: 123, title: 'Old Garden', artist: 'One',
    date: '', imageId: '', publicDomain: true);
  const met = Artwork(id: 123, title: 'Other Painting', artist: 'Two',
    date: '', imageId: '', publicDomain: true, museumSource: 'met',
    artworkType: 'Painting',
    remotePreviewUrl: 'https://images.metmuseum.org/example.jpg');

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    ArtDriftLocale.current.value = 'it';
  });

  test('legacy numeric AIC favorites migrate without losing selections', () async {
    SharedPreferences.setMockInitialValues({
      Favorites.legacyKey: <String>['123', 'not-a-number'],
    });
    final store = Favorites();
    await store.load();
    expect(store.contains(aic), isTrue);
    expect(store.contains(met), isFalse);
    expect(store.savedFrom([aic]), [aic]);
    await store.toggle(met);
    final restored = Favorites();
    await restored.load();
    expect(restored.contains(aic), isTrue);
    expect(restored.contains(met), isTrue);
    expect(restored.savedFrom([aic]).map((a) => a.catalogKey).toSet(),
      {'aic:123', 'met:123'});
  });

  test('remote-only favorites survive restart and can be removed', () async {
    final store = Favorites();
    await store.load();
    await store.toggle(met);
    final restored = Favorites();
    await restored.load();
    expect(restored.savedFrom([]).single.catalogKey, 'met:123');
    await restored.toggle(met);
    final emptied = Favorites();
    await emptied.load();
    expect(emptied.savedFrom([aic, met]), isEmpty);
  });


  for (final Object invalidCache in <Object>[false, <String>['old-cache']]) {
    test('wrong optional cache preference type does not block saved keys: $invalidCache', () async {
      SharedPreferences.setMockInitialValues({
        Favorites.keysKey: <String>['met:123', 'aic:123'],
        Favorites.snapshotsKey: invalidCache,
      });
      final store = Favorites();
      await store.load();
      expect(store.keys.toList(), ['met:123', 'aic:123']);
      expect(store.contains(met), isTrue);
      expect(store.savedFrom([aic]), [aic]);
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.get(Favorites.snapshotsKey), invalidCache);
      expect(prefs.getStringList(Favorites.keysKey), ['met:123', 'aic:123']);
    });
  }

  for (final String invalidCache in <String>['{broken', '[1,2]']) {
    test('malformed optional payload leaves prior storage unchanged: $invalidCache', () async {
      SharedPreferences.setMockInitialValues({
        Favorites.keysKey: <String>['aic:123', 'met:123'],
        Favorites.snapshotsKey: invalidCache,
      });
      final store = Favorites();
      await store.load();
      expect(store.keys.toList(), ['aic:123', 'met:123']);
      expect(store.savedFrom([aic]), [aic]);
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getString(Favorites.snapshotsKey), invalidCache);
    });
  }

  test('malformed rows do not discard later valid remote favorites or key order', () async {
    const later = Artwork(id: 456, title: 'Later work', artist: 'Three',
      date: '', imageId: '', publicDomain: true, museumSource: 'met');
    const added = Artwork(id: 789, title: 'Added work', artist: 'Four',
      date: '', imageId: '', publicDomain: true, museumSource: 'met');
    // 1e999 has valid JSON numeric syntax but can overflow the Dart double
    // parsed for thumbnail dimensions. Existing model calls num.toInt().
    final raw = '{"met:123":${jsonEncode(met.toJson())},'
        '"met:999":{"id":999,"museum_source":"met","thumbnail":{"width":1e999}},'
        '"met:456":${jsonEncode(later.toJson())},'
        '"met:444":${jsonEncode(met.toJson())},'
        '"met:555":false}';
    final storedKeys = <String>[
      'met:123', 'met:999', 'met:456', 'aic:123', 'met:444', 'met:555',
    ];
    SharedPreferences.setMockInitialValues({
      Favorites.keysKey: storedKeys,
      Favorites.snapshotsKey: raw,
    });
    final store = Favorites();
    await store.load();
    expect(store.keys.toList(), storedKeys);
    expect(store.savedFrom([aic]).map((a) => a.catalogKey).toList(),
      ['met:123', 'met:456', 'aic:123']);
    final prefs = await SharedPreferences.getInstance();
    // Load never overwrites malformed optional data or authority keys.
    expect(prefs.getString(Favorites.snapshotsKey), raw);
    expect(prefs.getStringList(Favorites.keysKey), storedKeys);

    // An ordinary later edit must not erase the valid remote row following
    // the malformed row. The existing write path still normalizes the
    // optional cache to recoverable snapshots for currently selected keys.
    await store.toggle(added);
    final restored = Favorites();
    await restored.load();
    expect(restored.keys, {...storedKeys, 'met:789'});
    expect(restored.savedFrom([aic]).map((a) => a.catalogKey).toSet(),
      {'met:123', 'met:456', 'aic:123', 'met:789'});
  });

  testWidgets('favorites heart preserves 1/3-width search and gear',
      (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });
    var count = 0;
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: ArtDriftToolbar(
      onSearch: () {}, onSettings: () {}, onFavorites: () => count++,
    ))));
    expect(tester.getSize(
      find.byKey(const Key('artdrift-search-control'))).width,
      closeTo(130, 1));
    final heart = find.byKey(const Key('artdrift-favorites-control'));
    expect(heart, findsOneWidget);
    await tester.tap(heart);
    expect(count, 1);
    expect(find.byKey(const Key('artdrift-settings-control')), findsOneWidget);
  });

  testWidgets('saved artwork is visible and removable inside shelf',
      (tester) async {
    final store = Favorites();
    await store.load();
    await store.toggle(aic);
    await tester.pumpWidget(MaterialApp(home: Builder(
      builder: (context) => Scaffold(body: TextButton(
        child: const Text('Open favorites'),
        onPressed: () => showArtFavoritesSheet(context,
          favorites: store, catalog: const [aic],
          onToggleFavorite: store.toggle),
      )),
    )));
    await tester.tap(find.text('Open favorites'));
    await tester.pumpAndSettle();
    expect(find.text('Preferiti'), findsOneWidget);
    expect(find.text('Old Garden'), findsOneWidget);
    await tester.tap(find.byKey(const Key('artdrift-unfavorite-aic:123')));
    await tester.pumpAndSettle();
    expect(find.textContaining('Nessuna opera tra i preferiti'), findsOneWidget);
    expect(store.keys, isEmpty);
  });

  testWidgets('empty favorite shelf renders guidance',
      (tester) async {
    final store = Favorites();
    await store.load();
    await tester.pumpWidget(MaterialApp(home: Builder(
      builder: (context) => Scaffold(body: TextButton(
        child: const Text('Open'),
        onPressed: () => showArtFavoritesSheet(context,
          favorites: store, catalog: const [aic],
          onToggleFavorite: store.toggle),
      )),
    )));
    await tester.tap(find.text('Open'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Nessuna opera tra i preferiti'), findsOneWidget);
  });
}
