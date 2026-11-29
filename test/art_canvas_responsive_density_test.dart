import 'dart:ui' show Rect;
import 'package:flutter_test/flutter_test.dart';
import 'package:drift_core/drift_core.dart';
import 'package:artdrift/canvas/infinite_gallery.dart';

void main() {
  test('desktop uses about six columns without changing phone density', () {
    expect(InfiniteGallery.masonryTileWidth(360), 208);
    expect(InfiniteGallery.masonryTileWidth(768), 208);
    expect(InfiniteGallery.masonryTileWidth(1023), 208);
    expect(InfiniteGallery.masonryTileWidth(1024), 288);
    expect(InfiniteGallery.masonryTileWidth(1758), 288);
    const seam = AspectMasonryWorld.gap;
    final visibleDesktopColumns = 1758 / (288 + seam);
    expect(visibleDesktopColumns, greaterThan(6));
    expect(visibleDesktopColumns, lessThan(6.2));
  });

  test('desktop widths grow entire tiles but preserve painting aspect', () {
    const sourceAspects = <double>[0.45, 0.8, 1, 1.65, 2.2];
    final mobileWorld = AspectMasonryWorld(sourceAspects);
    final desktopWorld =
        AspectMasonryWorld(sourceAspects, tileWidth: 288);
    final mobile = mobileWorld.visible(
        const Rect.fromLTWH(0, 0, 360, 800));
    final desktop = desktopWorld.visible(
        const Rect.fromLTWH(0, 0, 1758, 800));

    expect(mobile, isNotEmpty);
    expect(desktop, isNotEmpty);
    expect(mobile.every((tile) =>
        tile.rect.width == AspectMasonryWorld.columnWidth), isTrue);
    expect(desktop.every((tile) => tile.rect.width == 288), isTrue);

    for (final tile in desktop) {
      expect(tile.rect.width / tile.rect.height,
          closeTo(sourceAspects[tile.artworkIndex], 1e-8));
    }
  });
}
