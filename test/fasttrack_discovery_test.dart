import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/screens/search_sheet.dart';
import 'package:artdrift/models/artwork.dart';

void main() {
  testWidgets('300 new museum paintings have a distinct Explore entry',
      (tester) async {
    tester.view.physicalSize = const Size(360, 800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    var opened = 0;
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(body: Builder(builder: (context) =>
        Center(child: ElevatedButton(
          onPressed: () => showArtSearchSheet(context, const <Artwork>[],
            onOpenFastTrack: () { opened++; }),
          child: const Text('Explore'),
        )),
      )),
    ));
    await tester.tap(find.text('Explore'));
    await tester.pumpAndSettle();
    final entry = find.byKey(const Key('artdrift-fasttrack-300-entry'));
    expect(entry, findsOneWidget);
    await tester.ensureVisible(entry);
    await tester.tap(entry);
    await tester.pumpAndSettle();
    expect(opened, 1);
    expect(entry, findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('empty catalogs never suggest a new canvas without action',
      (tester) async {
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(body: Builder(builder: (context) =>
        ElevatedButton(
          onPressed: () => showArtSearchSheet(context, const <Artwork>[]),
          child: const Text('Search'),
        ),
      )),
    ));
    await tester.tap(find.text('Search'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('artdrift-fasttrack-300-entry')),
        findsNothing);
    expect(tester.takeException(), isNull);
  });
}
