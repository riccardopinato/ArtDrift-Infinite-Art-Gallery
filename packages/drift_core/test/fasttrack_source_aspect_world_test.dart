import 'dart:ui';

import 'package:flutter_test/flutter_test.dart';
import 'package:drift_core/drift_core.dart';

void main() {
  test('legacy GalleryDrift world geometry is identical by default', () {
    const old = InfiniteWorld();
    final rect = const Rect.fromLTWH(-200, -500, 1400, 1000);
    final one = old.visible(rect, 5);
    final two = old.visible(rect, 5);
    expect(one.map((t) => (t.key, t.artworkIndex, t.rect)),
      orderedEquals(two.map((t) => (t.key, t.artworkIndex, t.rect))));
  });

  test('optional 300-painting mosaic fits full original aspect exactly', () {
    const source = <double>[0.45, 0.66, 0.88, 1, 1.5, 2.4, 3.2];
    for (final width in [208.0, 288.0]) {
      final masonry = AspectMasonryWorld(source, tileWidth: width);
      final paintings = masonry.visible(
        const Rect.fromLTWH(-800, -1200, 2200, 3000),
        limit: 900);
      expect(paintings.length, greaterThan(25));
      for (final tile in paintings) {
        expect(tile.rect.width, width);
        expect(tile.rect.width / tile.rect.height,
            closeTo(source[tile.artworkIndex], 1e-8));
      }
      for (final column in paintings.map((t) => t.column).toSet()) {
        final sorted = paintings.where((t) => t.column == column).toList()
          ..sort((a,b) => a.rect.top.compareTo(b.rect.top));
        for (var i = 1; i < sorted.length; i++) {
          expect(sorted[i].rect.top,
              greaterThanOrEqualTo(sorted[i - 1].rect.bottom));
          expect(sorted[i].rect.top - sorted[i - 1].rect.bottom,
              closeTo(AspectMasonryWorld.gap, 1e-7));
        }
      }
    }
  });

  test('infinite negative and distant coordinates remain deterministic', () {
    final world = AspectMasonryWorld([.35, 1, 2.5, 4.8], tileWidth: 288);
    const far = Rect.fromLTWH(40000000, -70000000, 1700, 900);
    final first = world.visible(far, limit: 150, priorityViewport: far);
    final second = world.visible(far, limit: 150, priorityViewport: far);
    expect(first, isNotEmpty);
    expect(first.length, lessThanOrEqualTo(150));
    expect(first.map((t) => (t.key, t.artworkIndex, t.rect)),
        orderedEquals(second.map((t) => (t.key, t.artworkIndex, t.rect))));
  });

  test('short wide paintings remain visible after prioritization', () {
    final world = AspectMasonryWorld([5.0, 4.0, 3.7, 1.0], tileWidth: 208);
    const viewport = Rect.fromLTWH(-100, 0, 1080, 1800);
    final tiles = world.visible(
        const Rect.fromLTWH(-300, -650, 2000, 2800),
        limit: 180, priorityViewport: viewport);
    expect(tiles.any((t) => t.rect.overlaps(viewport)), isTrue);
    expect(tiles.length, lessThanOrEqualTo(180));
  });
}
