/// Public-domain artwork metadata from the Art Institute of Chicago API.
/// The institute's narrative description is NOT copied or redistributed.
class Artwork {
  const Artwork({
    required this.id,
    required this.title,
    required this.artist,
    required this.date,
    required this.imageId,
    required this.publicDomain,
    this.medium = '',
    this.origin = '',
    this.creditLine = '',
    this.artworkType = '',
    this.imageWidth,
    this.imageHeight,
    this.bootstrapAsset = '',
    this.museumSource = 'aic',
    this.remotePreviewUrl = '',
    this.remoteMuseumUrl = '',
    this.subjectTerms = const [],
    this.museumName = '',
    this.museumNativeId = '',
    this.rightsLicense = '',
    this.rightsEvidenceUrl = '',
    this.imageCreator = '',
    this.imageAttribution = '',
    this.imageLicenseUrl = '',
    this.imageModifications = '',
    this.sourceIdentity = '',
    this.commerciallyApproved = false,
    this.provenanceVerified = false,
    this.worldwideDistributionReviewed = false,
    this.rightsReviewReference = '',
    this.dimensions = '',
    this.technique = '',
    this.remoteFullUrl = '',
    this.pixelManifestAdditive = false,
  });

  final int id;
  final String title;
  final String artist;
  final String date;
  final String imageId;
  final bool publicDomain;
  final String medium;
  final String origin;
  final String creditLine;
  final String artworkType;
  final int? imageWidth;
  final int? imageHeight;
  /// Compact verified painting preview shipped with the app.
  final String bootstrapAsset;
  /// Officially sourced international results must retain source identity.
  final String museumSource;
  final String remotePreviewUrl;
  final String remoteMuseumUrl;
  final List<String> subjectTerms;
  final String museumName;
  final String museumNativeId;
  /// Specific digital-image rights: separate from the public-domain painting.
  final String rightsLicense;
  final String rightsEvidenceUrl;
  final String imageCreator, imageAttribution, imageLicenseUrl;
  final String imageModifications, sourceIdentity;

  /// Source-controlled release gates. Commons metadata never sets these.
  final bool commerciallyApproved, provenanceVerified;
  final bool worldwideDistributionReviewed;
  final String rightsReviewReference;
  final String dimensions;
  final String technique;
  final String remoteFullUrl;
  /// Newly acquired image source ID, deliberately outside the exact 4,500-key
  /// historical pixel-score manifest. Does not confer image/artist rights.
  final bool pixelManifestAdditive;
  String get displayedMuseum => museumName.isNotEmpty ? museumName :
      museumSource == 'commons' ? 'Wikimedia Commons' :
      museumSource == 'staedel' ? 'Städel Museum' :
      museumSource == 'met' ? 'The Metropolitan Museum of Art' :
      museumSource == 'cleveland' ? 'Cleveland Museum of Art' :
      museumSource == 'rijks' ? 'Rijksmuseum' :
      museumSource == 'nga' ? 'National Gallery of Art, Washington' :
      museumSource == 'ngamodern' ? 'National Gallery of Art, Washington' :
      museumSource == 'getty' ? 'J. Paul Getty Museum' :
      museumSource == 'smithsonian' ? 'Smithsonian American Art Museum' :
      museumSource == 'smk' ? 'SMK – National Gallery of Denmark' :
      museumSource == 'mia' ? 'Minneapolis Institute of Art' :
      museumSource == 'walters' ? 'The Walters Art Museum' :
      museumSource == 'yale' ? 'Yale Center for British Art' :
      museumSource == 'nationalmuseum' ? 'Nationalmuseum, Stockholm' :
      museumSource == 'detroit' ? 'Detroit Institute of Arts' :
      museumSource == 'belvedere' ? 'Belvedere, Vienna' :
      museumSource == 'wellcome' ? 'Wellcome Collection, London' :
      museumSource == 'europd' ? museumName :
      museumSource == 'parismusees' ? museumName :
      'Art Institute of Chicago';
  String get displayedLicense => rightsLicense.isNotEmpty ? rightsLicense :
      museumSource == 'aic' && publicDomain
          ? 'Public Domain' : 'Licenza immagine da verificare';

  bool get isCuratedCommons => museumSource == 'commons';
  bool get imageLicenseRequiresAttribution =>
      RegExp(r'^CC BY(?:-SA)? (?:2[.]0|2[.]5|3[.]0|4[.]0)$')
          .hasMatch(rightsLicense);

  bool get validImageLicenseLink {
    if (!imageLicenseRequiresAttribution) return true;
    final version = rightsLicense.split(' ').last;
    final family = rightsLicense.startsWith('CC BY-SA') ? 'by-sa' : 'by';
    return imageLicenseUrl ==
        'https://creativecommons.org/licenses/' + family + '/' + version + '/';
  }

  /// Legal/evidence checks for a specific file, independent of visibility.
  bool get curatedCommonsRightsEvidenceComplete {
    if (!isCuratedCommons || !publicDomain ||
        artworkType.toLowerCase() != 'painting' ||
        !commerciallyApproved || !provenanceVerified ||
        !worldwideDistributionReviewed ||
        rightsReviewReference.trim().isEmpty ||
        sourceIdentity != 'commons:' + id.toString() ||
        museumNativeId != id.toString() ||
        artist.trim().isEmpty || creditLine.trim().isEmpty ||
        imageAttribution.trim().isEmpty ||
        !(const <String>{'Public Domain', 'Public domain', 'CC0', 'CC0 1.0'}
          .contains(rightsLicense) || imageLicenseRequiresAttribution) ||
        !validImageLicenseLink) return false;
    return officialImageUrl(remotePreviewUrl, 'commons') &&
        (remoteFullUrl.isEmpty ||
         officialImageUrl(remoteFullUrl, 'commons')) &&
        officialCommonsFilePage(remoteMuseumUrl) &&
        officialCommonsFilePage(rightsEvidenceUrl);
  }

  /// A deliberate release-only build flag is required even after approval.
  bool get curatedCommonsReleaseReady =>
      const bool.fromEnvironment(
          'ARTDRIFT_ENABLE_CURATED_COMMONS', defaultValue: false) &&
      curatedCommonsRightsEvidenceComplete;

  static bool officialCommonsFilePage(String url) {
    final uri = Uri.tryParse(url);
    return uri != null && uri.scheme == 'https' &&
        uri.userInfo.isEmpty && (!uri.hasPort || uri.port == 443) &&
        uri.host.toLowerCase() == 'commons.wikimedia.org' &&
        (uri.path.startsWith('/wiki/File:') ||
         (uri.path == '/w/index.php' &&
          uri.queryParameters.containsKey('curid')));
  }

  /// Do not offer exports where required CC attribution cannot be retained.
  /// Existing NGA records without sourceIdentity stay untouched.
  bool get isCuratedOfficialNga =>
      museumSource == 'nga' && sourceIdentity.startsWith('nga:');

  bool get curatedNgaRightsEvidenceComplete {
    if (!isCuratedOfficialNga || !publicDomain ||
        artworkType.toLowerCase() != 'painting' ||
        !commerciallyApproved || !provenanceVerified ||
        !worldwideDistributionReviewed ||
        rightsLicense != 'CC0 1.0' ||
        imageLicenseUrl != 'https://creativecommons.org/publicdomain/zero/1.0/' ||
        imageCreator.trim().isEmpty || imageAttribution.trim().isEmpty ||
        rightsReviewReference !=
            'docs/ARTDRIFT_NGA_29_OPEN_ACCESS_SOURCE_VERIFIED_20261127.md' ||
        artist.trim().isEmpty || creditLine.trim().isEmpty ||
        museumName.trim().isEmpty) return false;
    final native = int.tryParse(museumNativeId);
    if (native == null || native <= 0 ||
        id != 4000000000 + native ||
        sourceIdentity != 'nga:' + native.toString()) return false;
    final source = Uri.tryParse(rightsEvidenceUrl);
    final original = Uri.tryParse(remoteMuseumUrl);
    return source != null &&
        source.scheme == 'https' &&
        source.host == 'www.nga.gov' &&
        source.path == '/artworks/free-images-and-open-access' &&
        original != null && original.scheme == 'https' &&
        original.host == 'www.nga.gov' &&
        original.path ==
            '/collection/art-object-page.' + native.toString() + '.html' &&
        officialImageUrl(remotePreviewUrl, 'nga') &&
        officialImageUrl(remoteFullUrl, 'nga') &&
        Uri.parse(remotePreviewUrl).path.startsWith('/iiif/') &&
        Uri.parse(remoteFullUrl).path.startsWith('/iiif/');
  }

  /// A separate test/release-only flag is essential for new NGA additions.
  bool get curatedNgaReleaseReady =>
      const bool.fromEnvironment(
          'ARTDRIFT_ENABLE_INSTITUTIONAL_NGA', defaultValue: false) &&
      curatedNgaRightsEvidenceComplete;

  /// Only images whose museum-native ID, metadata provenance and exact
  /// original museum-contributed Commons file agree can render.
  /// The independent import job validates each decoded WebP SHA256.
  bool get nationalmuseumRightsEvidenceComplete {
    if (museumSource != 'nationalmuseum' || !publicDomain ||
        artworkType.toLowerCase() != 'painting' ||
        rightsLicense != 'Public Domain' ||
        !pixelManifestAdditive || !hasBundledPreview ||
        museumName != 'Nationalmuseum, Stockholm' ||
        !officialCommonsFilePage(rightsEvidenceUrl) ||
        rightsEvidenceUrl != remoteMuseumUrl ||
        !officialImageUrl(remotePreviewUrl, 'nationalmuseum') ||
        !officialImageUrl(remoteFullUrl, 'nationalmuseum') ||
        title.trim().isEmpty || artist.trim().isEmpty) {
      return false;
    }
    final original = int.tryParse(museumNativeId);
    return original != null && original > 0 &&
        id == 10000000000 + original &&
        sourceIdentity == 'nationalmuseum:' + museumNativeId;
  }


  /// Public-domain Finnish Gallery painting, matched to an archived official
  /// Ateneum/Sinebrychoff accession and a separately licensed Commons bitmap.
  /// This gate cannot be enabled by source-only metadata or a Commons category.
  bool get fngRightsEvidenceComplete {
    if (museumSource != 'fng' || !publicDomain ||
        artworkType.toLowerCase() != 'painting' ||
        !pixelManifestAdditive || !hasBundledPreview ||
        !const <String>{
          'Ateneum Art Museum, Helsinki',
          'Sinebrychoff Art Museum, Helsinki',
        }.contains(museumName) ||
        !const <String>{'Public Domain', 'CC0'}.contains(rightsLicense) ||
        title.trim().isEmpty || artist.trim().isEmpty ||
        rightsReviewReference !=
          'docs/evidence/ARTDRIFT_FNG_SOURCE_IMAGE_RIGHTS_20261130.json' ||
        !officialCommonsFilePage(rightsEvidenceUrl) ||
        remoteMuseumUrl != rightsEvidenceUrl ||
        !officialImageUrl(remotePreviewUrl, 'fng') ||
        !officialImageUrl(remoteFullUrl, 'fng') ||
        remotePreviewUrl != remoteFullUrl ||
        (rightsLicense == 'CC0' &&
         imageLicenseUrl != 'https://creativecommons.org/publicdomain/zero/1.0/') ||
        (rightsLicense == 'Public Domain' &&
         imageLicenseUrl != 'https://creativecommons.org/publicdomain/mark/1.0/')) {
      return false;
    }
    final commonsId = int.tryParse(imageId);
    final native = museumNativeId.toUpperCase().replaceAll(
        RegExp(r'[^A-Z0-9]'), '');
    return commonsId != null && commonsId > 0 &&
        id == 11000000000 + commonsId &&
        native.length >= 4 &&
        sourceIdentity == 'fng:' + native;
  }

  /// DIA accession, Commons public-domain file and a bundled preview are
  /// all mandatory; a Commons category alone cannot make a row visible.
  bool get detroitRightsEvidenceComplete {
    if (museumSource != 'detroit' || !publicDomain ||
        artworkType.toLowerCase() != 'painting' ||
        !pixelManifestAdditive || !hasBundledPreview ||
        museumName != 'Detroit Institute of Arts' ||
        rightsLicense != 'Public Domain' ||
        imageLicenseUrl != 'https://creativecommons.org/publicdomain/mark/1.0/' ||
        rightsReviewReference !=
          'docs/evidence/ARTDRIFT_DETROIT_SOURCE_IMAGE_RIGHTS_20261130.json' ||
        !officialCommonsFilePage(rightsEvidenceUrl) ||
        !officialImageUrl(remotePreviewUrl, 'detroit') ||
        !officialImageUrl(remoteFullUrl, 'detroit') ||
        !remoteMuseumUrl.startsWith('https://dia.org/collection/') ||
        title.trim().isEmpty || artist.trim().isEmpty) return false;
    final commonsId = int.tryParse(imageId);
    return commonsId != null && commonsId > 0 &&
        id == 12000000000 + commonsId &&
        sourceIdentity == 'detroit:' + museumNativeId &&
        museumNativeId.trim().isNotEmpty;
  }

  /// EU old-master Klimt from Belvedere: exact accession in audited pack,
  /// individual Commons PD file plus a physically bundled preview required.
  bool get belvedereRightsEvidenceComplete {
    if (museumSource != 'belvedere' || !publicDomain ||
        artworkType.toLowerCase() != 'painting' ||
        !pixelManifestAdditive || !hasBundledPreview ||
        museumName != 'Belvedere, Vienna' ||
        rightsLicense != 'Public Domain' ||
        imageLicenseUrl != 'https://creativecommons.org/publicdomain/mark/1.0/' ||
        rightsReviewReference !=
          'docs/evidence/ARTDRIFT_BELVEDERE_SOURCE_IMAGE_RIGHTS_20261130.json' ||
        !officialCommonsFilePage(rightsEvidenceUrl) ||
        !officialImageUrl(remotePreviewUrl, 'belvedere') ||
        !officialImageUrl(remoteFullUrl, 'belvedere') ||
        !remoteMuseumUrl.startsWith('https://sammlung.belvedere.at/objects/') ||
        title.trim().isEmpty || artist.trim().isEmpty) return false;
    final commonsId = int.tryParse(imageId);
    return commonsId != null && commonsId > 0 &&
        id == 13000000000 + commonsId &&
        sourceIdentity == 'belvedere:' + museumNativeId &&
        museumNativeId.trim().isNotEmpty;
  }

  /// Wellcome Collection: independently licensed image and exact official work.
  bool get wellcomeRightsEvidenceComplete {
    if (museumSource != 'wellcome' || !publicDomain ||
        artworkType.toLowerCase() != 'painting' ||
        !pixelManifestAdditive || !hasBundledPreview ||
        museumName != 'Wellcome Collection, London' ||
        !const <String>{'Public Domain','CC0'}.contains(rightsLicense) ||
        rightsReviewReference != 'docs/evidence/ARTDRIFT_WELLCOME_IMAGE_RIGHTS_20261130.json' ||
        !officialImageUrl(remotePreviewUrl,'wellcome') ||
        !officialImageUrl(remoteFullUrl,'wellcome') ||
        !remotePreviewUrl.endsWith('/full/480,/0/default.jpg') ||
        !remoteMuseumUrl.startsWith('https://wellcomecollection.org/works/') ||
        !rightsEvidenceUrl.startsWith('https://api.wellcomecollection.org/catalogue/v2/images/') ||
        title.trim().isEmpty || artist.trim().isEmpty) return false;
    final native = museumNativeId;
    if (!RegExp(r'^[a-z0-9]{6,24}$').hasMatch(native) ||
        sourceIdentity != 'wellcome:' + native ||
        remoteMuseumUrl != 'https://wellcomecollection.org/works/' + native) return false;
    return rightsLicense == 'CC0'
        ? imageLicenseUrl == 'https://creativecommons.org/publicdomain/zero/1.0/'
        : imageLicenseUrl == 'https://creativecommons.org/publicdomain/mark/1.0/';
  }

  /// Distinct Yale University Art Gallery and European old paintings admitted
  /// by Fast Track 3.0 only after current per-file Commons PD + decoded WebP SHA.
  /// This cannot be enabled by category membership or an Australian museum page.
  bool get fastTrack3RightsEvidenceComplete {
    if (museumSource != 'museum3' || !publicDomain ||
        artworkType.toLowerCase() != 'painting' ||
        !pixelManifestAdditive || !hasBundledPreview ||
        rightsLicense != 'Public Domain' ||
        imageLicenseUrl != 'https://creativecommons.org/publicdomain/mark/1.0/' ||
        rightsReviewReference !=
          'docs/evidence/ARTDRIFT_FASTTRACK3_MUSEUM_IMAGE_RIGHTS_20261201.json' ||
        !officialCommonsFilePage(rightsEvidenceUrl) ||
        !officialImageUrl(remotePreviewUrl, 'museum3') ||
        !officialImageUrl(remoteFullUrl, 'museum3') ||
        remotePreviewUrl != remoteFullUrl ||
        title.trim().isEmpty || artist.trim().isEmpty ||
        imageWidth == null || imageHeight == null ||
        (imageWidth ?? 0) < 90 || (imageHeight ?? 0) < 90 ||
        (imageWidth ?? 1000) > 480 || (imageHeight ?? 1000) > 480) return false;
    final parts = sourceIdentity.split(':');
    if (parts.length != 3 || parts.first != 'museum3' ||
        parts[2] != museumNativeId) return false;
    final uri = Uri.tryParse(remoteMuseumUrl);
    final commonsId = int.tryParse(imageId);
    if (uri == null || commonsId == null || commonsId <= 0 ||
        id != 17000000000 + commonsId ||
        uri.scheme != 'https' || uri.userInfo.isNotEmpty ||
        (uri.hasPort && uri.port != 443)) return false;
    switch (parts[1]) {
      case 'yale_night_cafe':
        return museumName == 'Yale University Art Gallery, New Haven' &&
          museumNativeId == '1961.18.34' &&
          remoteMuseumUrl ==
            'https://artgallery.yale.edu/collections/objects/12507';
      case 'khm_peasant_wedding':
        return museumName == 'Kunsthistorisches Museum, Vienna' &&
          museumNativeId == 'GG_1027' &&
          remoteMuseumUrl ==
            'https://www.khm.at/en/artworks/peasant-wedding-the-joy-of-peasants-1893';
      case 'yale_whispered_words':
        return museumName == 'Yale University Art Gallery, New Haven' &&
          museumNativeId == '1982.111.5' &&
          remoteMuseumUrl ==
            'https://artgallery.yale.edu/collections/objects/26347';
      case 'yale_paradise_lost':
        return museumName == 'Yale University Art Gallery, New Haven' &&
          museumNativeId == '1971.114' &&
          remoteMuseumUrl ==
            'https://artgallery.yale.edu/collections/objects/9448';
      case 'yale_monet_boulevard':
        return museumName == 'Yale University Art Gallery, New Haven' &&
          museumNativeId == '1983.7.11' &&
          remoteMuseumUrl ==
            'https://artgallery.yale.edu/collections/objects/25965';
      case 'yale_monet_port_domois':
        return museumName == 'Yale University Art Gallery, New Haven' &&
          museumNativeId == '1983.7.10' &&
          remoteMuseumUrl ==
            'https://artgallery.yale.edu/collections/objects/25955';
      case 'yale_monet_giverny_garden':
        return museumName == 'Yale University Art Gallery, New Haven' &&
          museumNativeId == '1983.7.12' &&
          remoteMuseumUrl ==
            'https://artgallery.yale.edu/collections/objects/25976';
      case 'yale_cezanne_picnic':
        return museumName == 'Yale University Art Gallery, New Haven' &&
          museumNativeId == '1983.7.6' &&
          remoteMuseumUrl ==
            'https://artgallery.yale.edu/collections/objects/25543';
      case 'yale_cezanne_still_life':
        return museumName == 'Yale University Art Gallery, New Haven' &&
          museumNativeId == '2006.140.2' &&
          remoteMuseumUrl ==
            'https://artgallery.yale.edu/collections/objects/112770';
      case 'khm_hunters_in_snow':
        return museumName == 'Kunsthistorisches Museum, Vienna' &&
          museumNativeId == 'GG_1838' &&
          remoteMuseumUrl ==
            'https://www.khm.at/en/artworks/jaeger-im-schnee-winter-1511910';
      default:
        return false;
    }
  }

  /// Source-qualified individual old paintings across four European museums.
  /// Every museum name must map to its own official source host and prefix.
  bool get europeanMuseumRightsEvidenceComplete {
    if (museumSource != 'europd' || !publicDomain ||
        artworkType.toLowerCase() != 'painting' ||
        !pixelManifestAdditive || !hasBundledPreview ||
        !const <String>{'Public Domain','CC0'}.contains(rightsLicense) ||
        rightsReviewReference !=
          'docs/evidence/ARTDRIFT_FOUR_EUROPEAN_MUSEUMS_RIGHTS_20261130.json' ||
        !officialCommonsFilePage(rightsEvidenceUrl) ||
        !officialImageUrl(remotePreviewUrl,'europd') ||
        !officialImageUrl(remoteFullUrl,'europd') ||
        title.trim().isEmpty || artist.trim().isEmpty ||
        (rightsLicense == 'CC0' &&
         imageLicenseUrl != 'https://creativecommons.org/publicdomain/zero/1.0/') ||
        (rightsLicense == 'Public Domain' &&
         imageLicenseUrl != 'https://creativecommons.org/publicdomain/mark/1.0/')) {
      return false;
    }
    const names = <String,String>{
      'mauritshuis': 'Mauritshuis, The Hague',
      'brera': 'Pinacoteca di Brera, Milan',
      'national_gallery_london': 'The National Gallery, London',
      'khm_vienna': 'Kunsthistorisches Museum, Vienna',
      'mauritshuis_goldfinch': 'Mauritshuis, The Hague',
      'mauritshuis_view_delft': 'Mauritshuis, The Hague',
      'national_gallery_arnolfini': 'The National Gallery, London',
      'uffizi_venus': 'Uffizi Gallery, Florence',
    };
    const hosts = <String,String>{
      'mauritshuis': 'www.mauritshuis.nl',
      'brera': 'pinacotecabrera.org',
      'national_gallery_london': 'www.nationalgallery.org.uk',
      'khm_vienna': 'www.khm.at',
      'mauritshuis_goldfinch': 'www.mauritshuis.nl',
      'mauritshuis_view_delft': 'www.mauritshuis.nl',
      'national_gallery_arnolfini': 'www.nationalgallery.org.uk',
      'uffizi_venus': 'www.uffizi.it',
    };
    const prefixes = <String,String>{
      'mauritshuis': '/en/our-collection/artworks/',
      'brera': '/collezioni/collezione-on-line/',
      'national_gallery_london': '/paintings/',
      'khm_vienna': '/objektdb/detail/',
      'mauritshuis_goldfinch': '/en/our-collection/artworks/',
      'mauritshuis_view_delft': '/en/our-collection/artworks/',
      'national_gallery_arnolfini': '/paintings/',
      'uffizi_venus': '/en/artworks/',
    };
    final parts=sourceIdentity.split(':');
    if(parts.length!=3 || parts.first!='europd') return false;
    final key=parts[1];
    if(names[key]!=museumName || museumNativeId!=parts[2] ||
       museumNativeId.trim().isEmpty) return false;
    final uri=Uri.tryParse(remoteMuseumUrl);
    final commonsId=int.tryParse(imageId);
    return commonsId!=null && commonsId>0 &&
        id==15000000000+commonsId &&
        uri!=null && uri.scheme=='https' && uri.userInfo.isEmpty &&
        (!uri.hasPort || uri.port==443) &&
        uri.host==hosts[key] &&
        uri.path.startsWith(prefixes[key]!);
  }

  /// Paris Musées: strictly a real WebP, authenticated official object,
  /// museum inventory and per-image CC0 credit verified during source import.
  bool get parisMuseesRightsEvidenceComplete {
    if (museumSource != 'parismusees' || !publicDomain ||
        artworkType.toLowerCase() != 'painting' ||
        !pixelManifestAdditive || !hasBundledPreview ||
        museumName.trim().isEmpty || museumNativeId.trim().isEmpty ||
        title.trim().isEmpty || artist.trim().isEmpty ||
        rightsLicense != 'CC0' ||
        imageLicenseUrl != 'https://creativecommons.org/publicdomain/zero/1.0/' ||
        rightsReviewReference !=
            'docs/evidence/ARTDRIFT_PARISMUSEES_SOURCE_IMAGE_RIGHTS_20261130.json' ||
        !officialImageUrl(remotePreviewUrl,'parismusees') ||
        !officialImageUrl(remoteFullUrl,'parismusees') ||
        remotePreviewUrl != remoteFullUrl ||
        !commerciallyApproved || !provenanceVerified ||
        !worldwideDistributionReviewed) return false;
    final nid=int.tryParse(imageId);
    final uri=Uri.tryParse(remoteMuseumUrl);
    if(nid==null || nid<=0 || id!=16000000000+nid ||
       sourceIdentity!='parismusees:' + imageId + ':' + museumNativeId ||
       uri==null || uri.scheme!='https' || uri.userInfo.isNotEmpty ||
       (uri.hasPort && uri.port!=443) ||
       !const <String>{'parismuseescollections.paris.fr',
                       'www.parismuseescollections.paris.fr'}.contains(uri.host) ||
       uri.path!='/node/' + imageId ||
       rightsEvidenceUrl!=remoteMuseumUrl) return false;
    return true;
  }


  /// Modern NGA official Open Access images: source object and image rights.
  /// The 29 older, flag-gated NGA pilot records remain independently hidden.
  bool get ngaModernRightsEvidenceComplete {
    if (museumSource != 'ngamodern' || !publicDomain ||
        artworkType.toLowerCase() != 'painting' ||
        !pixelManifestAdditive || !hasBundledPreview ||
        museumName != 'National Gallery of Art, Washington' ||
        rightsLicense != 'CC0' ||
        imageLicenseUrl != 'https://creativecommons.org/publicdomain/zero/1.0/' ||
        rightsReviewReference !=
            'docs/evidence/ARTDRIFT_FT43_NGA_MODERN_20261202.json' ||
        rightsEvidenceUrl !=
            'https://www.nga.gov/artworks/free-images-and-open-access' ||
        !commerciallyApproved || !provenanceVerified ||
        !worldwideDistributionReviewed ||
        artist.trim().isEmpty || title.trim().isEmpty ||
        imageAttribution.trim().isEmpty || imageCreator.trim().isEmpty ||
        !RegExp(r'^[0-9a-f]{8}-[0-9a-f-]{27,32}$').hasMatch(imageId) ||
        !officialImageUrl(remotePreviewUrl,'ngamodern') ||
        !officialImageUrl(remoteFullUrl,'ngamodern') ||
        !Uri.parse(remotePreviewUrl).path.startsWith('/iiif/') ||
        !Uri.parse(remoteFullUrl).path.startsWith('/iiif/')) {
      return false;
    }
    final native=int.tryParse(museumNativeId);
    final uri=Uri.tryParse(remoteMuseumUrl);
    return native!=null && native>0 &&
      id==18000000000+native &&
      sourceIdentity=='ngamodern:' + museumNativeId &&
      uri!=null && uri.scheme=='https' && uri.host=='www.nga.gov' &&
      uri.userInfo.isEmpty && (!uri.hasPort || uri.port==443) &&
      uri.path=='/artworks/' + museumNativeId &&
      remotePreviewUrl.contains(imageId) && remoteFullUrl.contains(imageId);
  }

  bool get wallpaperAllowed =>
      museumSource != 'commons' && museumSource != 'staedel' &&
      !isCuratedOfficialNga;
  String get catalogKey => '$museumSource:$id';

  static bool officialImageUrl(String url, String museum) {
    final uri = Uri.tryParse(url);
    if (uri == null || uri.scheme != 'https' || uri.userInfo.isNotEmpty ||
        (uri.hasPort && uri.port != 443)) return false;
    const hosts = <String, Set<String>>{
      'aic': {'www.artic.edu'},
      'lenbachhaus': {'www.lenbachhaus.de'},
      'met': {'images.metmuseum.org'},
      'cleveland': {'openaccess-cdn.clevelandart.org',
        'clevelandart.org', 'www.clevelandart.org'},
      'rijks': {'iiif.micr.io'},
      'nga': {'api.nga.gov', 'media.nga.gov'},
      'ngamodern': {'api.nga.gov', 'media.nga.gov'},
      'getty': {'media.getty.edu'},
      'smithsonian': {'ids.si.edu', 'www.si.edu', 'si.edu'},
      'smk': {'iip.smk.dk', 'iip-thumb.smk.dk'},
      'mia': {'api.artsmia.org'},
      'walters': {'images.thewalters.org', 'art.thewalters.org'},
      'yale': {'images.collections.yale.edu'},
      'nationalmuseum': {'upload.wikimedia.org','thumb.wikimedia.org'},
      'fng': {'upload.wikimedia.org','thumb.wikimedia.org'},
      'detroit': {'upload.wikimedia.org','thumb.wikimedia.org'},
      'belvedere': {'upload.wikimedia.org','thumb.wikimedia.org'},
      'wellcome': {'iiif.wellcomecollection.org'},
      'europd': {'upload.wikimedia.org','thumb.wikimedia.org'},
      'museum3': {'upload.wikimedia.org','thumb.wikimedia.org'},
      'parismusees': {'apicollections.parismusees.paris.fr',
        'parismuseescollections.paris.fr',
        'www.parismuseescollections.paris.fr'},
      'commons': {'upload.wikimedia.org', 'thumb.wikimedia.org'},
    };
    if ((museum == 'commons' || museum == 'nationalmuseum' ||
         museum == 'fng' || museum == 'detroit' || museum == 'belvedere' ||
         museum == 'europd' || museum == 'museum3') &&
        !uri.path.startsWith('/wikipedia/commons/')) return false;
    if (museum == 'lenbachhaus' && !uri.path.startsWith('/fileadmin/')) return false;
    if (museum == 'parismusees' &&
        !uri.path.startsWith('/sites/default/files/')) return false;
    return hosts[museum]?.contains(uri.host.toLowerCase()) ?? false;
  }
  bool get hasBundledPreview => museumSource == 'aic'
      ? bootstrapAsset == 'assets/gallery/thumbs/$id.webp'
      : bootstrapAsset == 'assets/museums/thumbs/' + museumSource + '_$id.webp';

  static final RegExp _imageIdPattern = RegExp(r'^[0-9a-fA-F-]{16,64}$');
  bool get displayable {
    if (id <= 0 || !publicDomain) return false;
    if (isCuratedCommons) return curatedCommonsReleaseReady;
    if (isCuratedOfficialNga) return curatedNgaReleaseReady;
    if (museumSource == 'ngamodern') return ngaModernRightsEvidenceComplete;
    // Museum reproduction licence mismatch still unresolved.
    if (museumSource == 'staedel') return false;
    if (museumSource == 'aic') {
      return _imageIdPattern.hasMatch(imageId) &&
          (artworkType.isEmpty || artworkType.toLowerCase() == 'painting') &&
          (remotePreviewUrl.isEmpty || officialImageUrl(remotePreviewUrl, 'aic'));
    }
    if (museumSource == 'nationalmuseum') {
      return nationalmuseumRightsEvidenceComplete;
    }
    if (museumSource == 'fng') {
      return fngRightsEvidenceComplete;
    }
    if (museumSource == 'detroit') {
      return detroitRightsEvidenceComplete;
    }
    if (museumSource == 'belvedere') {
      return belvedereRightsEvidenceComplete;
    }
    if (museumSource == 'wellcome') return wellcomeRightsEvidenceComplete;
    if (museumSource == 'europd') return europeanMuseumRightsEvidenceComplete;
    if (museumSource == 'museum3') return fastTrack3RightsEvidenceComplete;
    if (museumSource == 'lenbachhaus') {
      final native = int.tryParse(museumNativeId);
      final uri = Uri.tryParse(remoteMuseumUrl);
      return native != null && id == 17000000000 + native &&
          sourceIdentity == 'lenbachhaus:' + museumNativeId &&
          artworkType == 'Painting' && pixelManifestAdditive && hasBundledPreview &&
          rightsLicense == 'CC0' &&
          imageLicenseUrl == 'https://creativecommons.org/publicdomain/zero/1.0/' &&
          rightsReviewReference == 'docs/evidence/ARTDRIFT_FASTTRACK43_MODERN_20261201.json' &&
          uri != null && uri.scheme == 'https' && uri.host == 'www.lenbachhaus.de' &&
          uri.userInfo.isEmpty && (!uri.hasPort || uri.port == 443) &&
          uri.path.endsWith('-' + museumNativeId) && rightsEvidenceUrl == remoteMuseumUrl &&
          officialImageUrl(remotePreviewUrl, 'lenbachhaus') && remoteFullUrl == remotePreviewUrl;
    }
    if (museumSource == 'parismusees') return parisMuseesRightsEvidenceComplete;
    if (!const <String>{'met','cleveland','rijks','nga','getty','smithsonian','smk','mia','walters','yale'}
        .contains(museumSource)) return false;
    return artworkType.toLowerCase() == 'painting' &&
        officialImageUrl(remotePreviewUrl, museumSource) &&
        (remoteFullUrl.isEmpty ||
         officialImageUrl(remoteFullUrl, museumSource));
  }

  double get naturalAspectRatio {
    if (imageWidth == null || imageHeight == null || imageHeight == 0) {
      return 1;
    }
    return (imageWidth! / imageHeight!).clamp(0.35, 3.0).toDouble();
  }

  String imageUrl({int width = 400}) {
    if (museumSource != 'aic') {
      if (width >= 600 && remoteFullUrl.isNotEmpty &&
          const <String>{
            'cleveland', 'commons', 'rijks', 'nga', 'ngamodern', 'getty', 'smk',
            'smithsonian',
          }.contains(museumSource) &&
          officialImageUrl(remoteFullUrl, museumSource)) {
        // Add Cleveland's CC0 print assets without altering Met's established
        // preview-only fallback behavior or other museum image contracts.
        return remoteFullUrl;
      }
      return remotePreviewUrl;
    }
    if (!hasBundledPreview && width <= 400 &&
        officialImageUrl(remotePreviewUrl, 'aic')) {
      return remotePreviewUrl;
    }
    final safeWidth = <int>{112, 200, 400, 600, 800, 843, 1200, 1686}
        .contains(width) ? width : 843;
    return 'https://www.artic.edu/iiif/2/$imageId/full/$safeWidth,/0/default.jpg';
  }

  String get museumUrl {
    if (museumSource == 'aic') return 'https://www.artic.edu/artworks/$id';
    final uri = Uri.tryParse(remoteMuseumUrl);
    const hosts = <String, Set<String>>{
      'met': {'www.metmuseum.org','metmuseum.org'},
      'lenbachhaus': {'www.lenbachhaus.de'},
      'cleveland': {'www.clevelandart.org','clevelandart.org'},
      'rijks': {'www.rijksmuseum.nl','rijksmuseum.nl','data.rijksmuseum.nl'},
      'nga': {'www.nga.gov','nga.gov'},
      'ngamodern': {'www.nga.gov','nga.gov'},
      'getty': {'www.getty.edu','getty.edu','data.getty.edu'},
      'smithsonian': {'americanart.si.edu','www.si.edu','si.edu',
        'npg.si.edu','asia.si.edu'},
      'smk': {'open.smk.dk', 'www.open.smk.dk', 'www.smk.dk', 'smk.dk'},
      'mia': {'collections.artsmia.org'},
      'walters': {'art.thewalters.org', 'www.thewalters.org',
        'purl.thewalters.org'},
      'yale': {'manifests.collections.yale.edu', 'britishart.yale.edu'},
      'nationalmuseum': {'commons.wikimedia.org'},
      'fng': {'commons.wikimedia.org'},
      'detroit': {'dia.org', 'www.dia.org'},
      'belvedere': {'sammlung.belvedere.at'},
      'wellcome': {'wellcomecollection.org'},
      'europd': {'www.mauritshuis.nl', 'pinacotecabrera.org', 'www.nationalgallery.org.uk', 'www.khm.at', 'www.uffizi.it'},
      'museum3': {'artgallery.yale.edu', 'www.khm.at'},
      'parismusees': {'parismuseescollections.paris.fr',
        'www.parismuseescollections.paris.fr'},
      'commons': {'commons.wikimedia.org'},
      'staedel': {'sammlung.staedelmuseum.de'},
    };
    if (uri != null && uri.scheme == 'https' && uri.userInfo.isEmpty &&
        (hosts[museumSource]?.contains(uri.host) ?? false)) {
      return remoteMuseumUrl;
    }
    const home = <String,String>{
      'met':'https://www.metmuseum.org/',
      'lenbachhaus':'https://www.lenbachhaus.de/',
      'cleveland':'https://www.clevelandart.org/',
      'rijks':'https://www.rijksmuseum.nl/en',
      'nga':'https://www.nga.gov/',
      'ngamodern':'https://www.nga.gov/',
      'getty':'https://www.getty.edu/art/collection/',
      'smithsonian':'https://www.si.edu/',
      'smk':'https://open.smk.dk/',
      'mia':'https://collections.artsmia.org/',
      'walters':'https://art.thewalters.org/',
      'yale':'https://britishart.yale.edu/',
      'nationalmuseum':'https://www.nationalmuseum.se/en/',
      'fng':'https://www.kansallisgalleria.fi/en/',
      'detroit':'https://dia.org/',
      'belvedere':'https://sammlung.belvedere.at/',
      'wellcome':'https://wellcomecollection.org/works/',
      'europd':'https://commons.wikimedia.org/',
      'museum3':'https://commons.wikimedia.org/',
      'parismusees':'https://parismuseescollections.paris.fr/',
      'commons':'https://commons.wikimedia.org/',
      'staedel':'https://sammlung.staedelmuseum.de/',
    };
    return home[museumSource] ?? 'https://www.artic.edu/';
  }

  /// Original factual caption built solely from metadata, not museum prose.
  /// Concise original prose assembled only from museum factual fields.
  String get shortDescription {
    final creator = artist.isEmpty ? 'un artista non identificato' : artist;
    final when = date.isEmpty ? '' : ', datata $date';
    final method = technique.isNotEmpty ? technique : medium;
    final how = method.isEmpty ? '' : ' Tecnica e materiali: $method.';
    final scale = dimensions.isEmpty ? '' : ' Dimensioni: $dimensions.';
    final where = origin.isEmpty ? '' : ' Origine: $origin.';
    final museum = (museumSource == 'aic' || isCuratedCommons) ? '' :
        ' Conservata presso $displayedMuseum.';
    return '«$title» è un’opera attribuita a $creator$when.$how$scale$where$museum';
  }

  static String _str(Object? value) => value is String ? value.trim() : '';
  static int? _int(Object? value) => value is num ? value.toInt() : null;

  factory Artwork.fromJson(Map<String, dynamic> json) {
    final thumb = json['thumbnail'];
    final image = thumb is Map ? thumb : const {};
    return Artwork(
      id: _int(json['id']) ?? 0,
      title: _str(json['title']).isEmpty ? 'Senza titolo' : _str(json['title']),
      artist: _str(json['artist_title']).isNotEmpty
          ? _str(json['artist_title']) : _str(json['artist_display']),
      date: _str(json['date_display']),
      imageId: _str(json['image_id']),
      publicDomain: json['is_public_domain'] == true,
      medium: _str(json['medium_display']),
      origin: _str(json['place_of_origin']),
      creditLine: _str(json['credit_line']),
      artworkType: _str(json['artwork_type_title']),
      imageWidth: _int(image['width']),
      imageHeight: _int(image['height']),
      bootstrapAsset: _str(json['bootstrap_asset']),
      museumSource: _str(json['museum_source']).isEmpty ? 'aic' : _str(json['museum_source']),
      remotePreviewUrl: _str(json['remote_preview_url']),
      remoteFullUrl: _str(json['remote_full_url']),
      pixelManifestAdditive: json['pixel_manifest_additive'] == true,
      museumName: _str(json['museum_name']),
      museumNativeId: _str(json['museum_native_id']),
      rightsLicense: _str(json['rights_license']),
      rightsEvidenceUrl: _str(json['rights_evidence_url']),
      imageCreator: _str(json['image_creator']),
      imageAttribution: _str(json['image_attribution']),
      imageLicenseUrl: _str(json['image_license_url']),
      imageModifications: _str(json['image_modifications']),
      sourceIdentity: _str(json['source_identity']),
      commerciallyApproved: json['commercially_approved'] == true,
      provenanceVerified: json['source_provenance_verified'] == true,
      worldwideDistributionReviewed:
          json['worldwide_distribution_reviewed'] == true,
      rightsReviewReference: _str(json['rights_review_reference']),
      dimensions: _str(json['dimensions_display']),
      technique: _str(json['technique_display']),
      remoteMuseumUrl: _str(json['remote_museum_url']),
      subjectTerms: (json['subject_terms'] is List)
          ? (json['subject_terms'] as List).whereType<String>().take(32).toList(growable: false)
          : const [],
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'title': title,
        'artist_title': artist,
        'date_display': date,
        'image_id': imageId,
        'is_public_domain': publicDomain,
        'medium_display': medium,
        'place_of_origin': origin,
        'credit_line': creditLine,
        'artwork_type_title': artworkType,
        'thumbnail': {'width': imageWidth, 'height': imageHeight},
        if (hasBundledPreview) 'bootstrap_asset': bootstrapAsset,
        if (museumSource != 'aic') 'museum_source': museumSource,
        if (remotePreviewUrl.isNotEmpty) 'remote_preview_url': remotePreviewUrl,
        if (remoteMuseumUrl.isNotEmpty) 'remote_museum_url': remoteMuseumUrl,
        if (subjectTerms.isNotEmpty) 'subject_terms': subjectTerms,
        if (remoteFullUrl.isNotEmpty) 'remote_full_url': remoteFullUrl,
        if (pixelManifestAdditive) 'pixel_manifest_additive': true,
        if (museumName.isNotEmpty) 'museum_name': museumName,
        if (museumNativeId.isNotEmpty) 'museum_native_id': museumNativeId,
        if (rightsLicense.isNotEmpty) 'rights_license': rightsLicense,
        if (rightsEvidenceUrl.isNotEmpty) 'rights_evidence_url': rightsEvidenceUrl,
        if (imageCreator.isNotEmpty) 'image_creator': imageCreator,
        if (imageAttribution.isNotEmpty) 'image_attribution': imageAttribution,
        if (imageLicenseUrl.isNotEmpty) 'image_license_url': imageLicenseUrl,
        if (imageModifications.isNotEmpty)
          'image_modifications': imageModifications,
        if (sourceIdentity.isNotEmpty) 'source_identity': sourceIdentity,
        if (commerciallyApproved) 'commercially_approved': true,
        if (provenanceVerified) 'source_provenance_verified': true,
        if (worldwideDistributionReviewed)
          'worldwide_distribution_reviewed': true,
        if (rightsReviewReference.isNotEmpty)
          'rights_review_reference': rightsReviewReference,
        if (dimensions.isNotEmpty) 'dimensions_display': dimensions,
        if (technique.isNotEmpty) 'technique_display': technique,
      };
}
).hasMatch(imageId) ||
        !officialImageUrl(remotePreviewUrl,'ngamodern') ||
        !officialImageUrl(remoteFullUrl,'ngamodern') ||
        !Uri.parse(remotePreviewUrl).path.startsWith('/iiif/') ||
        !Uri.parse(remoteFullUrl).path.startsWith('/iiif/')) {
      return false;
    }
    final native=int.tryParse(museumNativeId);
    final uri=Uri.tryParse(remoteMuseumUrl);
    return native!=null && native>0 &&
      id==18000000000+native &&
      sourceIdentity=='ngamodern:' + museumNativeId &&
      uri!=null && uri.scheme=='https' && uri.host=='www.nga.gov' &&
      uri.userInfo.isEmpty && (!uri.hasPort || uri.port==443) &&
      uri.path=='/artworks/' + museumNativeId &&
      remotePreviewUrl.contains(imageId) && remoteFullUrl.contains(imageId);
  }

  bool get wallpaperAllowed =>
      museumSource != 'commons' && museumSource != 'staedel' &&
      !isCuratedOfficialNga;
  String get catalogKey => '$museumSource:$id';

  static bool officialImageUrl(String url, String museum) {
    final uri = Uri.tryParse(url);
    if (uri == null || uri.scheme != 'https' || uri.userInfo.isNotEmpty ||
        (uri.hasPort && uri.port != 443)) return false;
    const hosts = <String, Set<String>>{
      'aic': {'www.artic.edu'},
      'lenbachhaus': {'www.lenbachhaus.de'},
      'met': {'images.metmuseum.org'},
      'cleveland': {'openaccess-cdn.clevelandart.org',
        'clevelandart.org', 'www.clevelandart.org'},
      'rijks': {'iiif.micr.io'},
      'nga': {'api.nga.gov', 'media.nga.gov'},
      'ngamodern': {'api.nga.gov', 'media.nga.gov'},
      'getty': {'media.getty.edu'},
      'smithsonian': {'ids.si.edu', 'www.si.edu', 'si.edu'},
      'smk': {'iip.smk.dk', 'iip-thumb.smk.dk'},
      'mia': {'api.artsmia.org'},
      'walters': {'images.thewalters.org', 'art.thewalters.org'},
      'yale': {'images.collections.yale.edu'},
      'nationalmuseum': {'upload.wikimedia.org','thumb.wikimedia.org'},
      'fng': {'upload.wikimedia.org','thumb.wikimedia.org'},
      'detroit': {'upload.wikimedia.org','thumb.wikimedia.org'},
      'belvedere': {'upload.wikimedia.org','thumb.wikimedia.org'},
      'wellcome': {'iiif.wellcomecollection.org'},
      'europd': {'upload.wikimedia.org','thumb.wikimedia.org'},
      'museum3': {'upload.wikimedia.org','thumb.wikimedia.org'},
      'parismusees': {'apicollections.parismusees.paris.fr',
        'parismuseescollections.paris.fr',
        'www.parismuseescollections.paris.fr'},
      'commons': {'upload.wikimedia.org', 'thumb.wikimedia.org'},
    };
    if ((museum == 'commons' || museum == 'nationalmuseum' ||
         museum == 'fng' || museum == 'detroit' || museum == 'belvedere' ||
         museum == 'europd' || museum == 'museum3') &&
        !uri.path.startsWith('/wikipedia/commons/')) return false;
    if (museum == 'lenbachhaus' && !uri.path.startsWith('/fileadmin/')) return false;
    if (museum == 'parismusees' &&
        !uri.path.startsWith('/sites/default/files/')) return false;
    return hosts[museum]?.contains(uri.host.toLowerCase()) ?? false;
  }
  bool get hasBundledPreview => museumSource == 'aic'
      ? bootstrapAsset == 'assets/gallery/thumbs/$id.webp'
      : bootstrapAsset == 'assets/museums/thumbs/' + museumSource + '_$id.webp';

  static final RegExp _imageIdPattern = RegExp(r'^[0-9a-fA-F-]{16,64}$');
  bool get displayable {
    if (id <= 0 || !publicDomain) return false;
    if (isCuratedCommons) return curatedCommonsReleaseReady;
    if (isCuratedOfficialNga) return curatedNgaReleaseReady;
    if (museumSource == 'ngamodern') return ngaModernRightsEvidenceComplete;
    // Museum reproduction licence mismatch still unresolved.
    if (museumSource == 'staedel') return false;
    if (museumSource == 'aic') {
      return _imageIdPattern.hasMatch(imageId) &&
          (artworkType.isEmpty || artworkType.toLowerCase() == 'painting') &&
          (remotePreviewUrl.isEmpty || officialImageUrl(remotePreviewUrl, 'aic'));
    }
    if (museumSource == 'nationalmuseum') {
      return nationalmuseumRightsEvidenceComplete;
    }
    if (museumSource == 'fng') {
      return fngRightsEvidenceComplete;
    }
    if (museumSource == 'detroit') {
      return detroitRightsEvidenceComplete;
    }
    if (museumSource == 'belvedere') {
      return belvedereRightsEvidenceComplete;
    }
    if (museumSource == 'wellcome') return wellcomeRightsEvidenceComplete;
    if (museumSource == 'europd') return europeanMuseumRightsEvidenceComplete;
    if (museumSource == 'museum3') return fastTrack3RightsEvidenceComplete;
    if (museumSource == 'lenbachhaus') {
      final native = int.tryParse(museumNativeId);
      final uri = Uri.tryParse(remoteMuseumUrl);
      return native != null && id == 17000000000 + native &&
          sourceIdentity == 'lenbachhaus:' + museumNativeId &&
          artworkType == 'Painting' && pixelManifestAdditive && hasBundledPreview &&
          rightsLicense == 'CC0' &&
          imageLicenseUrl == 'https://creativecommons.org/publicdomain/zero/1.0/' &&
          rightsReviewReference == 'docs/evidence/ARTDRIFT_FASTTRACK43_MODERN_20261201.json' &&
          uri != null && uri.scheme == 'https' && uri.host == 'www.lenbachhaus.de' &&
          uri.userInfo.isEmpty && (!uri.hasPort || uri.port == 443) &&
          uri.path.endsWith('-' + museumNativeId) && rightsEvidenceUrl == remoteMuseumUrl &&
          officialImageUrl(remotePreviewUrl, 'lenbachhaus') && remoteFullUrl == remotePreviewUrl;
    }
    if (museumSource == 'parismusees') return parisMuseesRightsEvidenceComplete;
    if (!const <String>{'met','cleveland','rijks','nga','getty','smithsonian','smk','mia','walters','yale'}
        .contains(museumSource)) return false;
    return artworkType.toLowerCase() == 'painting' &&
        officialImageUrl(remotePreviewUrl, museumSource) &&
        (remoteFullUrl.isEmpty ||
         officialImageUrl(remoteFullUrl, museumSource));
  }

  double get naturalAspectRatio {
    if (imageWidth == null || imageHeight == null || imageHeight == 0) {
      return 1;
    }
    return (imageWidth! / imageHeight!).clamp(0.35, 3.0).toDouble();
  }

  String imageUrl({int width = 400}) {
    if (museumSource != 'aic') {
      if (width >= 600 && remoteFullUrl.isNotEmpty &&
          const <String>{
            'cleveland', 'commons', 'rijks', 'nga', 'ngamodern', 'getty', 'smk',
            'smithsonian',
          }.contains(museumSource) &&
          officialImageUrl(remoteFullUrl, museumSource)) {
        // Add Cleveland's CC0 print assets without altering Met's established
        // preview-only fallback behavior or other museum image contracts.
        return remoteFullUrl;
      }
      return remotePreviewUrl;
    }
    if (!hasBundledPreview && width <= 400 &&
        officialImageUrl(remotePreviewUrl, 'aic')) {
      return remotePreviewUrl;
    }
    final safeWidth = <int>{112, 200, 400, 600, 800, 843, 1200, 1686}
        .contains(width) ? width : 843;
    return 'https://www.artic.edu/iiif/2/$imageId/full/$safeWidth,/0/default.jpg';
  }

  String get museumUrl {
    if (museumSource == 'aic') return 'https://www.artic.edu/artworks/$id';
    final uri = Uri.tryParse(remoteMuseumUrl);
    const hosts = <String, Set<String>>{
      'met': {'www.metmuseum.org','metmuseum.org'},
      'lenbachhaus': {'www.lenbachhaus.de'},
      'cleveland': {'www.clevelandart.org','clevelandart.org'},
      'rijks': {'www.rijksmuseum.nl','rijksmuseum.nl','data.rijksmuseum.nl'},
      'nga': {'www.nga.gov','nga.gov'},
      'ngamodern': {'www.nga.gov','nga.gov'},
      'getty': {'www.getty.edu','getty.edu','data.getty.edu'},
      'smithsonian': {'americanart.si.edu','www.si.edu','si.edu',
        'npg.si.edu','asia.si.edu'},
      'smk': {'open.smk.dk', 'www.open.smk.dk', 'www.smk.dk', 'smk.dk'},
      'mia': {'collections.artsmia.org'},
      'walters': {'art.thewalters.org', 'www.thewalters.org',
        'purl.thewalters.org'},
      'yale': {'manifests.collections.yale.edu', 'britishart.yale.edu'},
      'nationalmuseum': {'commons.wikimedia.org'},
      'fng': {'commons.wikimedia.org'},
      'detroit': {'dia.org', 'www.dia.org'},
      'belvedere': {'sammlung.belvedere.at'},
      'wellcome': {'wellcomecollection.org'},
      'europd': {'www.mauritshuis.nl', 'pinacotecabrera.org', 'www.nationalgallery.org.uk', 'www.khm.at', 'www.uffizi.it'},
      'museum3': {'artgallery.yale.edu', 'www.khm.at'},
      'parismusees': {'parismuseescollections.paris.fr',
        'www.parismuseescollections.paris.fr'},
      'commons': {'commons.wikimedia.org'},
      'staedel': {'sammlung.staedelmuseum.de'},
    };
    if (uri != null && uri.scheme == 'https' && uri.userInfo.isEmpty &&
        (hosts[museumSource]?.contains(uri.host) ?? false)) {
      return remoteMuseumUrl;
    }
    const home = <String,String>{
      'met':'https://www.metmuseum.org/',
      'lenbachhaus':'https://www.lenbachhaus.de/',
      'cleveland':'https://www.clevelandart.org/',
      'rijks':'https://www.rijksmuseum.nl/en',
      'nga':'https://www.nga.gov/',
      'ngamodern':'https://www.nga.gov/',
      'getty':'https://www.getty.edu/art/collection/',
      'smithsonian':'https://www.si.edu/',
      'smk':'https://open.smk.dk/',
      'mia':'https://collections.artsmia.org/',
      'walters':'https://art.thewalters.org/',
      'yale':'https://britishart.yale.edu/',
      'nationalmuseum':'https://www.nationalmuseum.se/en/',
      'fng':'https://www.kansallisgalleria.fi/en/',
      'detroit':'https://dia.org/',
      'belvedere':'https://sammlung.belvedere.at/',
      'wellcome':'https://wellcomecollection.org/works/',
      'europd':'https://commons.wikimedia.org/',
      'museum3':'https://commons.wikimedia.org/',
      'parismusees':'https://parismuseescollections.paris.fr/',
      'commons':'https://commons.wikimedia.org/',
      'staedel':'https://sammlung.staedelmuseum.de/',
    };
    return home[museumSource] ?? 'https://www.artic.edu/';
  }

  /// Original factual caption built solely from metadata, not museum prose.
  /// Concise original prose assembled only from museum factual fields.
  String get shortDescription {
    final creator = artist.isEmpty ? 'un artista non identificato' : artist;
    final when = date.isEmpty ? '' : ', datata $date';
    final method = technique.isNotEmpty ? technique : medium;
    final how = method.isEmpty ? '' : ' Tecnica e materiali: $method.';
    final scale = dimensions.isEmpty ? '' : ' Dimensioni: $dimensions.';
    final where = origin.isEmpty ? '' : ' Origine: $origin.';
    final museum = (museumSource == 'aic' || isCuratedCommons) ? '' :
        ' Conservata presso $displayedMuseum.';
    return '«$title» è un’opera attribuita a $creator$when.$how$scale$where$museum';
  }

  static String _str(Object? value) => value is String ? value.trim() : '';
  static int? _int(Object? value) => value is num ? value.toInt() : null;

  factory Artwork.fromJson(Map<String, dynamic> json) {
    final thumb = json['thumbnail'];
    final image = thumb is Map ? thumb : const {};
    return Artwork(
      id: _int(json['id']) ?? 0,
      title: _str(json['title']).isEmpty ? 'Senza titolo' : _str(json['title']),
      artist: _str(json['artist_title']).isNotEmpty
          ? _str(json['artist_title']) : _str(json['artist_display']),
      date: _str(json['date_display']),
      imageId: _str(json['image_id']),
      publicDomain: json['is_public_domain'] == true,
      medium: _str(json['medium_display']),
      origin: _str(json['place_of_origin']),
      creditLine: _str(json['credit_line']),
      artworkType: _str(json['artwork_type_title']),
      imageWidth: _int(image['width']),
      imageHeight: _int(image['height']),
      bootstrapAsset: _str(json['bootstrap_asset']),
      museumSource: _str(json['museum_source']).isEmpty ? 'aic' : _str(json['museum_source']),
      remotePreviewUrl: _str(json['remote_preview_url']),
      remoteFullUrl: _str(json['remote_full_url']),
      pixelManifestAdditive: json['pixel_manifest_additive'] == true,
      museumName: _str(json['museum_name']),
      museumNativeId: _str(json['museum_native_id']),
      rightsLicense: _str(json['rights_license']),
      rightsEvidenceUrl: _str(json['rights_evidence_url']),
      imageCreator: _str(json['image_creator']),
      imageAttribution: _str(json['image_attribution']),
      imageLicenseUrl: _str(json['image_license_url']),
      imageModifications: _str(json['image_modifications']),
      sourceIdentity: _str(json['source_identity']),
      commerciallyApproved: json['commercially_approved'] == true,
      provenanceVerified: json['source_provenance_verified'] == true,
      worldwideDistributionReviewed:
          json['worldwide_distribution_reviewed'] == true,
      rightsReviewReference: _str(json['rights_review_reference']),
      dimensions: _str(json['dimensions_display']),
      technique: _str(json['technique_display']),
      remoteMuseumUrl: _str(json['remote_museum_url']),
      subjectTerms: (json['subject_terms'] is List)
          ? (json['subject_terms'] as List).whereType<String>().take(32).toList(growable: false)
          : const [],
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'title': title,
        'artist_title': artist,
        'date_display': date,
        'image_id': imageId,
        'is_public_domain': publicDomain,
        'medium_display': medium,
        'place_of_origin': origin,
        'credit_line': creditLine,
        'artwork_type_title': artworkType,
        'thumbnail': {'width': imageWidth, 'height': imageHeight},
        if (hasBundledPreview) 'bootstrap_asset': bootstrapAsset,
        if (museumSource != 'aic') 'museum_source': museumSource,
        if (remotePreviewUrl.isNotEmpty) 'remote_preview_url': remotePreviewUrl,
        if (remoteMuseumUrl.isNotEmpty) 'remote_museum_url': remoteMuseumUrl,
        if (subjectTerms.isNotEmpty) 'subject_terms': subjectTerms,
        if (remoteFullUrl.isNotEmpty) 'remote_full_url': remoteFullUrl,
        if (pixelManifestAdditive) 'pixel_manifest_additive': true,
        if (museumName.isNotEmpty) 'museum_name': museumName,
        if (museumNativeId.isNotEmpty) 'museum_native_id': museumNativeId,
        if (rightsLicense.isNotEmpty) 'rights_license': rightsLicense,
        if (rightsEvidenceUrl.isNotEmpty) 'rights_evidence_url': rightsEvidenceUrl,
        if (imageCreator.isNotEmpty) 'image_creator': imageCreator,
        if (imageAttribution.isNotEmpty) 'image_attribution': imageAttribution,
        if (imageLicenseUrl.isNotEmpty) 'image_license_url': imageLicenseUrl,
        if (imageModifications.isNotEmpty)
          'image_modifications': imageModifications,
        if (sourceIdentity.isNotEmpty) 'source_identity': sourceIdentity,
        if (commerciallyApproved) 'commercially_approved': true,
        if (provenanceVerified) 'source_provenance_verified': true,
        if (worldwideDistributionReviewed)
          'worldwide_distribution_reviewed': true,
        if (rightsReviewReference.isNotEmpty)
          'rights_review_reference': rightsReviewReference,
        if (dimensions.isNotEmpty) 'dimensions_display': dimensions,
        if (technique.isNotEmpty) 'technique_display': technique,
      };
}
