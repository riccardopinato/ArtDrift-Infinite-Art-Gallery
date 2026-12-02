/// Incremental CC0 catalog pack count verified by the 3 x 100 source gate.
/// Keep historic source-image counts independent of remote-only additions.
const int fastTrackClevelandCount = 300;

/// Genuine image-backed CC0 paintings acquired from official Walters static CSV.
const int fastTrackWaltersCount = 100;

/// Additional verified Walters CC0 real WebPs in additive wave 2; 0 until CI
/// has decoded the images, linked native IDs and committed the catalog.
const int fastTrackWaltersWave2Count = 20;

// Count admitted only after exact public-domain, image, dedup and catalogue gates.
// This is *additive*: preserves Cleveland 300 and Walters 100 immutable packs.
const int fastTrackYaleCount = 177;

/// Exact new unique Smithsonian painting IDs not already in bundled catalogs.
/// Source import updates this only after file rights / binary SHA256 QA.
const int fastTrackSmithsonianNetNewCount = 30;

/// Additional image-backed Smithsonian paintings beyond prior pinned previews.
const int fastTrackSmithsonianNewPinnedCount = 30;

/// Exact source-ID and per-image-PDM verified Nationalmuseum Stockholm pack.
const int fastTrackNationalmuseumNetNewCount = 99;
const int fastTrackNationalmuseumNewPinnedCount = 99;
const int fastTrackNationalmuseumWave2NetNewCount = 30;
const int fastTrackNationalmuseumWave2PinnedCount = 30;
const int fastTrackNationalmuseumWave3NetNewCount = 99;
const int fastTrackNationalmuseumWave3PinnedCount = 99;

/// Finnish National Gallery archival accession plus individually CC0/PDM
/// verified Commons WebP count; zero until source bytes pass every gate.
const int fastTrackFngNetNewCount = 16;
const int fastTrackFngNewPinnedCount = 16;
const int fastTrackDetroitNetNewCount = 4;
const int fastTrackDetroitNewPinnedCount = 4;
const int fastTrackBelvedereNetNewCount = 2;
const int fastTrackBelvedereNewPinnedCount = 2;
const int fastTrackWellcomeNetNewCount = 16;
const int fastTrackWellcomePinnedCount = 16;
const int fastTrackEuMultiNetNewCount = 1;
const int fastTrackEuMultiPinnedCount = 1;
/// Paris Musées: only authenticated official object + individually CC0 image WebPs.
const int fastTrackParisMuseesNetNewCount = 77;
const int fastTrackParisMuseesPinnedCount = 77;

/// Fast Track 3.0: exact accession + individually PD photographed museum works.
/// Yale University Art Gallery is NOT Yale Center for British Art.
const int fastTrackMuseum3NetNewCount = 10;
const int fastTrackMuseum3PinnedCount = 10;

/// Fourth independent Nationalmuseum Stockholm LIDO + Commons PDM bitmap wave.
/// Source IDs are always distinct from the original three waves (228 works).
const int fastTrackNationalmuseumWave4NetNewCount = 99;
const int fastTrackNationalmuseumWave4PinnedCount = 99;

/// Additional pixel-ranked, source-verified local CC0 images.
const int fastTrackColorWaltersCount = 100;
const int fastTrackColorClevelandCount = 5;
const int fastTrackColorCount = fastTrackColorWaltersCount + fastTrackColorClevelandCount;

const int fastTrackLenbachhausCount = 40;

/// Real NGA modern oil/painting CC0 images, admitted only after source+pixel QA.
const int fastTrackNgaModernCount = 150;
/// Seven acquired NGA images remain on official-page media-availability HOLD.
const int fastTrackNgaModernDisplayCount = 143;
