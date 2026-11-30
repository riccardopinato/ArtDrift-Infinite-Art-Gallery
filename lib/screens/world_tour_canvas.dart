import 'package:flutter/material.dart';

import '../canvas/infinite_gallery.dart';
import '../models/artwork.dart';
import '../ui/localization.dart';

/// An optional globe-spanning, image-backed museum mix.
///
/// Its playlist, camera and tile placement are separate from the user's
/// original Home. It makes no network requests when opened.
class ArtWorldTourCanvasScreen extends StatelessWidget {
  const ArtWorldTourCanvasScreen({
    super.key,
    required this.artworks,
    required this.onOpen,
    this.onOpenAtRect,
  });

  final List<Artwork> artworks;
  final void Function(Artwork, List<Artwork>) onOpen;
  final void Function(Artwork, Rect, List<Artwork>)? onOpenAtRect;

  static const titles = <String, String>{
    'it': 'Giro del mondo', 'en': 'World museum tour',
    'fr': 'Tour des musées', 'es': 'Vuelta al mundo',
    'de': 'Museumsweltreise', 'pt': 'Volta ao mundo',
  };
  static const museums = <String, String>{
    'it': 'musei', 'en': 'museums', 'fr': 'musées',
    'es': 'museos', 'de': 'Museen', 'pt': 'museus',
  };
  static const works = <String, String>{
    'it': 'opere', 'en': 'artworks', 'fr': 'œuvres',
    'es': 'obras', 'de': 'Werke', 'pt': 'obras',
  };

  @override
  Widget build(BuildContext context) {
    final language = ArtDriftLocale.current.value;
    final museumCount = artworks.map((art) => art.displayedMuseum).toSet().length;
    return Scaffold(
      body: Stack(fit: StackFit.expand, children: [
        InfiniteGallery(
          artworks: artworks,
          cameraKey: 'artdrift.worldTour.v1.camera',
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
                maxWidth: MediaQuery.sizeOf(context).width * .53,
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Material(
                    color: const Color(0xE51B1B22),
                    borderRadius: BorderRadius.circular(12),
                    child: IconButton(
                      key: const Key('artdrift-world-tour-back'),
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
                          Text(titles[language] ?? titles['en']!,
                            maxLines: 2, overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                              color: Colors.white, fontSize: 14,
                              fontWeight: FontWeight.w600)),
                          const SizedBox(height: 3),
                          Text('$museumCount ${museums[language] ?? museums['en']}'
                               ' · ${artworks.length} ${works[language] ?? works['en']}',
                            maxLines: 2, overflow: TextOverflow.ellipsis,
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
