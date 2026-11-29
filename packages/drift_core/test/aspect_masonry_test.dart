import 'dart:ui';
import 'package:flutter_test/flutter_test.dart';
import 'package:drift_core/drift_core.dart';

void main() {
  test('every source-proportioned masonry tile fills its geometry', () {
    const aspects = <double>[0.45, 0.66, 0.88, 1, 1.5, 2.4, 3.2];
    final masonry = AspectMasonryWorld(aspects);
    final tiles = masonry.visible(
      const Rect.fromLTWH(-920, -1200, 2400, 3000), limit: 600);
    expect(tiles.length, greaterThan(20));
    for (final tile in tiles) {
      expect(tile.rect.width / tile.rect.height,
          closeTo(aspects[tile.artworkIndex], 1e-9));
      expect(tile.rect.width, AspectMasonryWorld.columnWidth);
      expect(tile.rect.height, greaterThan(0));
    }
    for (final column in tiles.map((t) => t.column).toSet()) {
      final vertical = tiles.where((t) => t.column == column).toList()
        ..sort((a, b) => a.rect.top.compareTo(b.rect.top));
      for (var i = 1; i < vertical.length; i++) {
        expect(vertical[i].rect.top,
            greaterThanOrEqualTo(vertical[i - 1].rect.bottom));
        expect(vertical[i].rect.top - vertical[i - 1].rect.bottom,
            closeTo(AspectMasonryWorld.gap, 1e-7));
      }
    }
  });

  test('negative and far away positions are stable, sparse and bounded', () {
    final masonry = AspectMasonryWorld([0.3, 0.75, 1.6, 2.7]);
    const view = Rect.fromLTWH(87654321, -76543210, 1900, 1500);
    final a = masonry.visible(view, limit: 100,
        priorityViewport: view);
    final b = masonry.visible(view, limit: 100,
        priorityViewport: view);
    expect(a, isNotEmpty);
    expect(a.length, lessThanOrEqualTo(100));
    expect(b.map((t) => (t.key, t.artworkIndex, t.rect)),
        orderedEquals(a.map((t) => (t.key, t.artworkIndex, t.rect))));
  });

  test('legacy layout stays identical when masonry is not opted in', () {
    const world = InfiniteWorld();
    final rect = const Rect.fromLTWH(-420, -350, 960, 870);
    final a = world.visible(rect, 7);
    final b = world.visible(rect, 7);
    expect(a.map((t) => (t.key, t.artworkIndex, t.rect)),
        orderedEquals(b.map((t) => (t.key, t.artworkIndex, t.rect))));
  });
}
