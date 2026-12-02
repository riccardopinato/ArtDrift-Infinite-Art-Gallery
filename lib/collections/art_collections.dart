import '../models/artwork.dart';

/// A collection is an explainable, entirely local filter over *existing*
/// museum metadata. It does not invent an image subject or artistic movement.
class ArtCollection {
  const ArtCollection(this.id, this.names, this.hints);
  final String id;
  final Map<String, String> names;
  final Map<String, String> hints;

  String title(String language) => names[language] ?? names['en']!;
  String subtitle(String language) => hints[language] ?? hints['en']!;

  bool contains(Artwork art) => ArtCollections.matches(this, art);
}

class ArtCollections {
  ArtCollections._();

  static const all = <ArtCollection>[
    ArtCollection('landscapes',
      {'it':'Paesaggi', 'en':'Landscapes', 'fr':'Paysages',
       'es':'Paisajes', 'de':'Landschaften', 'pt':'Paisagens'},
      {'it':'Titoli e soggetti verificabili', 'en':'Titles and documented subjects',
       'fr':'Titres et sujets documentés', 'es':'Títulos y temas documentados',
       'de':'Titel und dokumentierte Themen', 'pt':'Títulos e temas documentados'}),
    ArtCollection('portraits',
      {'it':'Ritratti', 'en':'Portraits', 'fr':'Portraits',
       'es':'Retratos', 'de':'Porträts', 'pt':'Retratos'},
      {'it':'Persone e autoritratti', 'en':'People and self-portraits',
       'fr':'Personnes et autoportraits', 'es':'Personas y autorretratos',
       'de':'Menschen und Selbstporträts', 'pt':'Pessoas e autorretratos'}),
    ArtCollection('flowers',
      {'it':'Fiori e giardini', 'en':'Flowers and gardens', 'fr':'Fleurs et jardins',
       'es':'Flores y jardines', 'de':'Blumen und Gärten', 'pt':'Flores e jardins'},
      {'it':'Natura nella pittura', 'en':'Nature in paintings',
       'fr':'La nature en peinture', 'es':'Naturaleza en pintura',
       'de':'Natur in der Malerei', 'pt':'Natureza na pintura'}),
    ArtCollection('seascapes',
      {'it':'Mare e acqua', 'en':'Seas and water', 'fr':'Mers et eaux',
       'es':'Mares y agua', 'de':'Meer und Wasser', 'pt':'Mares e água'},
      {'it':'Marine, fiumi e laghi', 'en':'Marine scenes, rivers and lakes',
       'fr':'Marines, fleuves et lacs', 'es':'Marinas, ríos y lagos',
       'de':'Seestücke, Flüsse und Seen', 'pt':'Marinhas, rios e lagos'}),
    ArtCollection('still-life',
      {'it':'Nature morte', 'en':'Still lifes', 'fr':'Natures mortes',
       'es':'Bodegones', 'de':'Stillleben', 'pt':'Naturezas-mortas'},
      {'it':'Oggetti e composizioni', 'en':'Objects and arrangements',
       'fr':'Objets et compositions', 'es':'Objetos y composiciones',
       'de':'Objekte und Arrangements', 'pt':'Objetos e composições'}),
    ArtCollection('nineteenth-century',
      {'it':'Ottocento', 'en':'19th century', 'fr':'XIXe siècle',
       'es':'Siglo XIX', 'de':'19. Jahrhundert', 'pt':'Século XIX'},
      {'it':'Date esplicite nei metadati', 'en':'Explicit dates in museum records',
       'fr':'Dates explicites des musées', 'es':'Fechas explícitas del museo',
       'de':'Explizite Museumsdaten', 'pt':'Datas explícitas dos museus'}),
    ArtCollection('twentieth-century',
      {'it':'Novecento', 'en':'20th century', 'fr':'XXe siècle',
       'es':'Siglo XX', 'de':'20. Jahrhundert', 'pt':'Século XX'},
      {'it':'Date esplicite nei metadati', 'en':'Explicit dates in museum records',
       'fr':'Dates explicites des musées', 'es':'Fechas explícitas del museo',
       'de':'Explizite Museumsdaten', 'pt':'Datas explícitas dos museus'}),
    ArtCollection('museum-met',
      {'it':'The Met', 'en':'The Met', 'fr':'The Met',
       'es':'The Met', 'de':'The Met', 'pt':'The Met'},
      {'it':'Metropolitan Museum of Art', 'en':'Metropolitan Museum of Art',
       'fr':'Metropolitan Museum of Art', 'es':'Metropolitan Museum of Art',
       'de':'Metropolitan Museum of Art', 'pt':'Metropolitan Museum of Art'}),
    ArtCollection('museum-cleveland',
      {'it':'Cleveland', 'en':'Cleveland', 'fr':'Cleveland',
       'es':'Cleveland', 'de':'Cleveland', 'pt':'Cleveland'},
      {'it':'Cleveland Museum of Art', 'en':'Cleveland Museum of Art',
       'fr':'Cleveland Museum of Art', 'es':'Cleveland Museum of Art',
       'de':'Cleveland Museum of Art', 'pt':'Cleveland Museum of Art'}),
    ArtCollection('museum-nga',
      {'it':'National Gallery', 'en':'National Gallery', 'fr':'National Gallery',
       'es':'National Gallery', 'de':'National Gallery', 'pt':'National Gallery'},
      {'it':'Washington, D.C.', 'en':'Washington, D.C.',
       'fr':'Washington, D.C.', 'es':'Washington, D.C.',
       'de':'Washington, D.C.', 'pt':'Washington, D.C.'}),
    ArtCollection('museum-nga-modern',
      {'it':'NGA · Arte moderna', 'en':'NGA · Modern art',
       'fr':'NGA · Art moderne', 'es':'NGA · Arte moderno',
       'de':'NGA · Moderne Kunst', 'pt':'NGA · Arte moderna'},
      {'it':'Dipinti dal 1870 al 1955', 'en':'Paintings from 1870 to 1955',
       'fr':'Peintures de 1870 à 1955', 'es':'Pinturas de 1870 a 1955',
       'de':'Gemälde von 1870 bis 1955', 'pt':'Pinturas de 1870 a 1955'}),
    ArtCollection('museum-rijks',
      {'it':'Rijksmuseum', 'en':'Rijksmuseum', 'fr':'Rijksmuseum',
       'es':'Rijksmuseum', 'de':'Rijksmuseum', 'pt':'Rijksmuseum'},
      {'it':'Amsterdam', 'en':'Amsterdam', 'fr':'Amsterdam',
       'es':'Ámsterdam', 'de':'Amsterdam', 'pt':'Amsterdã'}),
    ArtCollection('museum-smithsonian',
      {'it':'Smithsonian', 'en':'Smithsonian', 'fr':'Smithsonian',
       'es':'Smithsonian', 'de':'Smithsonian', 'pt':'Smithsonian'},
      {'it':'Smithsonian Institution', 'en':'Smithsonian Institution',
       'fr':'Smithsonian Institution', 'es':'Smithsonian Institution',
       'de':'Smithsonian Institution', 'pt':'Smithsonian Institution'}),
  ];

  // Word boundaries use non-letters rather than substring matching. Thus
  // "sea" never matches "season". Metadata may be in several languages.
  static final _year19 = RegExp(r'(?<!\d)18\d{2}(?!\d)');
  static final _year20 = RegExp(r'(?<!\d)19\d{2}(?!\d)');
  static final _nineteenth = RegExp(
    r'19th century|xix(?:e|ème)? siècle|siglo xix|19\. jahrhundert',
    caseSensitive: false);
  static final _twentieth = RegExp(
    r'20th century|xx(?:e|ème)? siècle|siglo xx|20\. jahrhundert',
    caseSensitive: false);
  static final _nonLetter = RegExp(r'[^a-zà-ÿ0-9]+');

  static bool _hasTokens(Artwork art, List<String> aliases) {
    final searchable = [
      art.title, ...art.subjectTerms,
    ].join(' ').toLowerCase().replaceAll(_nonLetter, ' ');
    final bounded = ' $searchable ';
    return aliases.any((word) => bounded.contains(' $word '));
  }

  static bool matches(ArtCollection collection, Artwork art) {
    if (!art.displayable) return false;
    switch (collection.id) {
      case 'landscapes':
        return _hasTokens(art, ['landscape','landscapes','paesaggio',
          'paesaggi','paysage','paisaje','landschaft','landschap',
          'mountain','mountains','montagna','montagne','forest',
          'foresta','bosco','valley','valle']);
      case 'portraits':
        return _hasTokens(art, ['portrait','portraits','ritratto','ritratti',
          'retrato','porträt','portraiture','self portrait']);
      case 'flowers':
        return _hasTokens(art, ['flower','flowers','fiore','fiori','floral',
          'garden','gardens','giardino','giardini','fleur','fleurs',
          'blumen','rose','roses','iris','tulip','tulips','lilies']);
      case 'seascapes':
        return _hasTokens(art, ['sea','seascape','marine','ocean','coast',
          'shore','river','lake','mare','marina','lago','fiume','mer',
          'oceano','ocean','beach','spiaggia','waterfall','cascata',
          'pond','stagno']);
      case 'still-life':
        return _hasTokens(art, ['still life','stillleben','natura morta',
          'nature morte','bodegón','bodegon','stilleven','naturaleza muerta']);
      case 'nineteenth-century':
        return _year19.hasMatch(art.date) || _nineteenth.hasMatch(art.date);
      case 'twentieth-century':
        return _year20.hasMatch(art.date) || _twentieth.hasMatch(art.date);
      case 'museum-met': return art.museumSource == 'met';
      case 'museum-cleveland': return art.museumSource == 'cleveland';
      case 'museum-nga': return art.museumSource == 'nga' ||
          art.museumSource == 'ngamodern';
      case 'museum-nga-modern': return art.museumSource == 'ngamodern';
      case 'museum-rijks': return art.museumSource == 'rijks';
      case 'museum-smithsonian': return art.museumSource == 'smithsonian';
      default: return false;
    }
  }

  static List<Artwork> members(
      ArtCollection collection, Iterable<Artwork> catalog) =>
      List.unmodifiable(catalog.where(collection.contains));

  static List<ArtCollection> available(Iterable<Artwork> catalog,
      {int minMembers = 3}) {
    final items = catalog.toList(growable: false);
    return all.where((collection) {
      var found = 0;
      for (final artwork in items) {
        if (collection.contains(artwork) && ++found >= minMembers) return true;
      }
      return false;
    }).toList(growable: false);
  }
}
