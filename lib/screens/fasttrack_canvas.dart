import 'package:flutter/material.dart';

import '../canvas/infinite_gallery.dart';
import '../models/artwork.dart';
import '../ui/localization.dart';

/// ART_ONLY source-verified acquisition canvas, with independent camera.
///
/// Never inserts network-dependent works into the original 2400-item
/// source-bound home playlist: saved world coordinates remain unchanged.
class FastTrackCanvasScreen extends StatelessWidget {
  const FastTrackCanvasScreen({
    super.key,
    required this.artworks,
    required this.onOpen,
    this.onOpenAtRect,
  });

  final List<Artwork> artworks;
  final void Function(Artwork, List<Artwork>) onOpen;
  final void Function(Artwork, Rect, List<Artwork>)? onOpenAtRect;

  static const _titles = <String, String>{
    'it': 'Novità · 300 dipinti',
    'en': 'New · 300 paintings',
    'fr': 'Nouveautés · 300 peintures',
    'es': 'Novedades · 300 pinturas',
    'de': 'Neu · 300 Gemälde',
    'pt': 'Novidades · 300 pinturas',
  };

  static const _subtitles = <String, String>{
    'it': 'Cleveland Museum of Art · Immagini CC0',
    'en': 'Cleveland Museum of Art · CC0 images',
    'fr': 'Cleveland Museum of Art · Images CC0',
    'es': 'Cleveland Museum of Art · Imágenes CC0',
    'de': 'Cleveland Museum of Art · CC0-Bilder',
    'pt': 'Cleveland Museum of Art · Imagens CC0',
  };

  @override
  Widget build(BuildContext context) {
    final language = ArtDriftLocale.current.value;
    return Scaffold(
      body: Stack(fit: StackFit.expand, children: [
        InfiniteGallery(
          artworks: artworks,
          // New geometry uses a distinct camera key; no legacy world-ID
          // coordinates are ever remapped to cropped/mismatched paintings.
          cameraKey: 'artdrift.fasttrack2.cleveland.masonry.v1.camera',
          preserveOriginalAspect: true,
          onOpen: (art) => onOpen(art, artworks),
          onOpenAtRect: onOpenAtRect == null ? null
              : (art, rect) => onOpenAtRect!(art, rect, artworks),
        ),
        Positioned(
          top: 0, right: 12,
          child: SafeArea(
            bottom: false,
            child: ConstrainedBox(
              constraints: BoxConstraints(
                maxWidth: MediaQuery.sizeOf(context).width * 0.53,
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Material(
                    color: const Color(0xE51B1B22),
                    borderRadius: BorderRadius.circular(12),
                    child: IconButton(
                      key: const Key('artdrift-fasttrack-300-back'),
                      tooltip: MaterialLocalizations.of(context)
                          .backButtonTooltip,
                      onPressed: () => Navigator.pop(context),
                      icon: const Icon(Icons.arrow_back_rounded),
                      color: Colors.white,
                    ),
                  ),
                  const SizedBox(height: 8),
                  DecoratedBox(
                    decoration: BoxDecoration(
                      color: const Color(0xEC1B1B22),
                      borderRadius: BorderRadius.circular(11),
                    ),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 12, vertical: 9),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(_titles[language] ?? _titles['en']!,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                              color: Colors.white, fontSize: 14,
                              fontWeight: FontWeight.w600)),
                          const SizedBox(height: 3),
                          Text(_subtitles[language] ?? _subtitles['en']!,
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                                color: Colors.white70, fontSize: 10)),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ]),
    );
  }
}
