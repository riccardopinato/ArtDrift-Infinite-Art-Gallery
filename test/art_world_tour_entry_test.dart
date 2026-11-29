import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/ui/gallery_toolbar.dart';
import 'package:artdrift/ui/localization.dart';

void main() {
  testWidgets('world tour is accessible with one tap on a narrow phone',
      (tester) async {
    ArtDriftLocale.current.value = 'it';
    var visits = 0;
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(body: Center(
        child: SizedBox(width: 360, height: 80,
          child: ArtDriftToolbar(
            onSearch: () {},
            onSettings: () {},
            onFavorites: () {},
            onWorldTour: () => visits++,
          )),
      )),
    ));
    final entry = find.byKey(const Key('artdrift-world-tour-control'));
    expect(entry, findsOneWidget);
    await tester.tap(entry);
    expect(visits, 1);
  });

  testWidgets('original toolbar still works without optional world tour',
      (tester) async {
    var searches = 0;
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(body: SizedBox(width: 360, height: 80,
        child: ArtDriftToolbar(
          onSearch: () => searches++,
          onSettings: () {},
          onFavorites: () {},
        ),
      )),
    ));
    expect(find.byKey(const Key('artdrift-world-tour-control')),
        findsNothing);
    await tester.tap(find.byKey(const Key('artdrift-search-control')));
    expect(searches, 1);
  });
}
