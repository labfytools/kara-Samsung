"""Download routes documented by music providers."""
from dataclasses import dataclass
import re
from urllib.parse import urlsplit

from _kara_import_result import ImportIssue

ALL = "Toutes les sources"
YOUTUBE = "YouTube Music"
ARTIST_SITES = "Sites d’artistes et de labels"
ARCHIVE = "Internet Archive"
JAMENDO = "Jamendo"
AUDIO_HOSTS = {YOUTUBE: "youtube", ARCHIVE: "archive.org", JAMENDO: "api.jamendo.com"}
ARCHIVE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
JAMENDO_ID = re.compile(r"[1-9][0-9]{0,11}")
OPEN_LICENSES = {
    "CC0 1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC BY 3.0": "https://creativecommons.org/licenses/by/3.0/",
    "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
}


def archive_identifier(parts):
    if (parts.scheme != "https" or parts.netloc not in {"archive.org", "www.archive.org"}
            or parts.query or parts.fragment):
        return None
    path = parts.path.removesuffix("/").split("/")
    if len(path) == 3 and path[1] == "details" and ARCHIVE_ID.fullmatch(path[2]):
        return path[2]
    return None


def jamendo_identifier(parts):
    if (parts.scheme != "https" or parts.netloc not in {"jamendo.com", "www.jamendo.com"}
            or parts.query or parts.fragment):
        return None
    match = re.fullmatch(r"/(track|album)/([1-9][0-9]{0,11})(?:/[A-Za-z0-9_-]{1,160})?/?", parts.path)
    return (match[1], match[2]) if match else None


YOUTUBE_TRACK_PREFIX = "parole://piste-youtube/"
YOUTUBE_TRACK = re.compile(r"(MPRE[A-Za-z0-9_-]{5,120})/([1-9][0-9]{0,2})/([A-Za-z0-9_-]{11})")


def youtube_track_selection(url):
    """Identify the exact album, catalogue position and video of a queued track."""
    if not isinstance(url, str) or not url.startswith(YOUTUBE_TRACK_PREFIX):
        return None
    match = YOUTUBE_TRACK.fullmatch(url.removeprefix(YOUTUBE_TRACK_PREFIX))
    if not match or int(match[2]) > 150:
        raise ValueError("Sélection de piste YouTube Music invalide.")
    return match[1], int(match[2]), match[3]


def youtube_track_target(album, position, video):
    target = f"{YOUTUBE_TRACK_PREFIX}{album}/{position}/{video}"
    youtube_track_selection(target)
    return target


def audio_source(url):
    if isinstance(url, str) and url.startswith(YOUTUBE_TRACK_PREFIX):
        return YOUTUBE
    try:
        parts = urlsplit(url)
    except ValueError:
        return ""
    if archive_identifier(parts):
        return ARCHIVE
    if jamendo_identifier(parts):
        return JAMENDO
    return YOUTUBE if parts.hostname in {"music.youtube.com", "www.youtube.com", "youtube.com", "youtu.be"} else ""


def license_for(value):
    if not isinstance(value, str) or len(value) > 120:
        return ""
    try:
        parsed = urlsplit(value)
    except ValueError:
        return ""
    if (parsed.scheme not in {"http", "https"} or parsed.netloc not in {"creativecommons.org", "www.creativecommons.org"}
            or parsed.query or parsed.fragment):
        return ""
    url = "https://creativecommons.org" + parsed.path.rstrip("/") + "/"
    return url if url in OPEN_LICENSES.values() else ""


@dataclass(frozen=True)
class ManualProvider:
    host: str
    downloads: str
    help: str
    album_hosts: re.Pattern
    album_path: re.Pattern
    licenses: tuple = ()
    require_reference: bool = False
    require_license: bool = False

    def release_reference(self, value):
        # Only the public edition URL is provenance. Account, payment and
        # signed download URLs are private and never travel through the queue.
        try:
            parts = urlsplit(value)
        except ValueError as error:
            raise ImportIssue("path", "Adresse publique d’édition invalide.") from error
        if (len(value) > 400 or parts.scheme != "https" or not self.album_hosts.fullmatch(parts.netloc)
                or not self.album_path.fullmatch(parts.path) or parts.query or parts.fragment):
            raise ImportIssue("path", "Indique la page publique de l’édition, sans paramètres ni lien temporaire.")
        if parts.netloc.endswith((".local", ".localhost", ".internal", ".test", ".onion", ".arpa")):
            raise ImportIssue("path", "Utilise la page publique de l’artiste ou du label.")
        return f"https://{parts.netloc}{parts.path.rstrip('/')}"

    def provenance(self, reference, license_url):
        if self.require_reference and not reference:
            raise ImportIssue("path", "Indique la page publique du téléchargement officiel.")
        if self.require_license and not license_url:
            raise ImportIssue("path", "Indique la licence affichée sur la page publique.")
        if license_url and license_url not in self.licenses:
            raise ImportIssue("path", "Licence non prise en charge par ce fournisseur.")
        return self.release_reference(reference) if reference else "", license_url


MANUAL = {
    "Bandcamp": ManualProvider(
        "bandcamp.com", "https://bandcamp.com/",
        "https://get.bandcamp.help/en/articles/15263192-can-i-re-download-my-purchases",
        re.compile(r"[a-z0-9](?:[a-z0-9-]{0,62})\.bandcamp\.com"),
        re.compile(r"/(?:album|track)/[a-z0-9][a-z0-9-]{0,159}/?")),
    "Qobuz": ManualProvider(
        "qobuz.com", "https://www.qobuz.com/",
        "https://help.qobuz.com/en/articles/369151-tutorial-how-to-download-without-qobuz-downloader",
        re.compile(r"(?:www\.|open\.)?qobuz\.com"),
        re.compile(r"/(?:[a-z]{2}-[a-z]{2}/)?album/(?:[a-z0-9][a-z0-9-]{0,159}/)?[a-z0-9]{5,30}/?")),
    "SoundCloud": ManualProvider(
        "soundcloud.com", "https://soundcloud.com/",
        "https://help.soundcloud.com/hc/en-us/articles/115003448787-Downloading-tracks",
        re.compile(r"(?:www\.)?soundcloud\.com"),
        re.compile(r"/[a-z0-9][a-z0-9_-]{0,89}/(?:sets/)?[a-z0-9][a-z0-9_-]{0,159}/?")),
    "Free Music Archive": ManualProvider(
        "freemusicarchive.org", "https://freemusicarchive.org/",
        "https://freemusicarchive.org/License_Guide",
        re.compile(r"(?:www\.)?freemusicarchive\.org"),
        re.compile(r"/music/(?:[A-Za-z0-9_%-]{1,90}/){1,2}[A-Za-z0-9_%-]{1,140}/?"),
        tuple(OPEN_LICENSES.values()), require_reference=True, require_license=True),
    ARTIST_SITES: ManualProvider(
        "", "", "",
        re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}"),
        re.compile(r"/[A-Za-z0-9_~.%+/-]{1,290}"), tuple(OPEN_LICENSES.values()), require_reference=True),
    JAMENDO: ManualProvider(
        "jamendo.com", "https://www.jamendo.com/",
        "https://developer.jamendo.com/v3.0/authentication",
        re.compile(r"(?:www\.)?jamendo\.com"),
        re.compile(r"/(?:track|album)/[1-9][0-9]{0,11}(?:/[A-Za-z0-9_-]{1,160})?/?"),
        tuple(OPEN_LICENSES.values()), require_reference=True, require_license=True),
}
