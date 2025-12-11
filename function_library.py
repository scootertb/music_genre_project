import requests
from bs4 import BeautifulSoup
import re
import time
import aiohttp
import asyncio
import string

# MISC FUNCTIONS
####################################################################################
def normalize_apostrophes(text):
    if not text:
        return text
    # replace common unicode apostrophes with ASCII '
    return text.replace("’", "'").replace("`", "'").replace("‘", "'")



####################################################################################
# EXTRACTION FUNCTIONS
####################################################################################

def extract_from_infoboxes(soup):
    COMMON_GENRES = [
    "pop", "rock", "hip hop", "hip-hop", "rap", "r&b", "rnb", "country", "jazz",
    "dance", "electronic", "edm", "metal", "soul",
    "blues", "funk", "folk", "classical", "house", "techno",
    "trance", "reggae", "k-pop", "disco", "trap", "grunge",
    "emo", "indie", "alternative", "synth", "merengue", "rage",
    "torch", "drum and bass", "slowcore"
    ]

    rows = soup.find('td', attrs= {'class' : 'infobox-data category hlist'})
    if not rows:
        rows = soup.find('div', attrs= {'class' : 'hlist'})

    if not rows:
        #print('Error getting genre from infobox')
        return []

    genres_info = []
    for row in rows.find_all('a'):
        raw = row.get('title', '').lower()

        if not any(g in raw for g in COMMON_GENRES):
            continue

        if len(raw) > 0:
            if raw.count('template') < 1:
                genres_info.append(raw)
        else:
            pass

    return genres_info

def extract_from_categories(soup):
    COMMON_GENRES = [
    "pop", "rock", "hip hop", "rap", "r&b", "rnb", "country", "jazz",
    "dance", "electronic", "edm", "metal", "soul",
    "blues", "funk", "folk", "classical", "house", "techno",
    "trance", "reggae", "k-pop", "disco", "trap", "grunge",
    "emo", "indie", "alternative", "synth"
    ]

    rows = soup.find('div', attrs = {'id' : 'mw-normal-catlinks'})
    if not rows:
        print("Error getting genre from categories")
        return []

    genres_cat = []
    for row in rows.find_all('a'):
        raw = row.get('title', '').lower()

        if any(x in raw for x in ['discographies', 'stubs', 'albums', 'singers', 'musicians', 'groups', 'records', 'artists', 'films', 'rapper', 'dances', 'written', 'winners', 'duos', 'award']):
            continue

        if not any(g in raw for g in COMMON_GENRES):
            continue

        genre = raw.replace('category:', '')

        genres_cat.append(genre)

    return genres_cat

#######################################################################################################
# DISAMBIGUATION FUNCTION
##############################################################################

def disambig_page(soup, artist):
    
    links = soup.select("div.mw-parser-output li")

    base_url = "https://en.wikipedia.org/"

    for li in links:
        if str(li).find(artist) > 0:
            a = li.select('a', '')[0]
            href = a.get('href', '')
    
    html_url = base_url + href

    return html_url

#########################################################################
# SEARCH AND FETCH FUNCTIONS
#########################################################################

def search_wiki_title(session, artist, song):
    #query = f"{song} {artist} song"
    query = f"{artist} {song}"
    SEARCH_URL = "https://en.wikipedia.org/w/api.php"

    search_params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "format": "json"
    }
    
    r = session.get(SEARCH_URL, params=search_params, timeout=25)
    r.raise_for_status()
    

    translator = str.maketrans('', '', string.punctuation)
    song = normalize_apostrophes(song)
    results = r.json()["query"]["search"]
    for result in results:
        if song.lower().rstrip('.').translate(translator).strip() in result['title'].lower().translate(translator).strip():
            page_title = result['title']

        if page_title is not None:
            break
        else:
            page_title = None

    return page_title

def search_wiki_title_backup(session, artist, song):
    query = f"{song}"
    #query = f"{song} {artist} song"
    SEARCH_URL = "https://en.wikipedia.org/w/api.php"

    search_params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "format": "json"
    }
    
    r = session.get(SEARCH_URL, params=search_params, timeout=25)
    r.raise_for_status()
    
    translator = str.maketrans('', '', string.punctuation)
    song = normalize_apostrophes(song)
    results = r.json()["query"]["search"]
    for result in results:
        if song.lower().rstrip('.').translate(translator).strip() in result['title'].lower().translate(translator).strip():
            page_title = result['title']

        if page_title is not None:
            break
        else:
            page_title = None

    return page_title

def fetch_page(session, page_title):
    """Download a Wikipedia page."""
    url = f"https://en.wikipedia.org/wiki/{page_title.replace(' ', '_')}"
    try:
        html = session.get(url, timeout=25).text
    except:
        print("Error fetching html")
        return None
    return BeautifulSoup(html, "html.parser")

#############################################################################
# FULL PIPELINE
#############################################################################

def get_song_genre(session, song, artist):
    if re.search('\(\w+.+\)', song):
        song = re.sub('\(\w+.+\)','', song)
    #if re.search('\[\w+.+\]', song):
    #   song = re.sub('\[\w+.+\]','', song)

    if song == 'Cake By The Ocean':
        artist = 'DNCE'

    try:
        page_title = search_wiki_title(session, artist, song)
        if page_title == None:
            raise Exception
    except:
        try:
            page_title = search_wiki_title_backup(session, artist, song)
        except:
            return []

    try:
        soup = fetch_page(session, page_title)
        genres = extract_from_infoboxes(soup)

        if len(genres) == 0:
            genres = extract_from_categories(soup)
    except:
        genres = []


    return genres

def batch_get_genres(session, song_list, artist_list):
    results = []

    for i, (song, artist) in enumerate(zip(song_list, artist_list)):
        genres = get_song_genre(session, song, artist)
        results.append(genres)

        if i % 50 == 0:
            print(f"{i} processed...")

        time.sleep(0.05)  
    return results

#######################################################################
# ASYNC PIPELINE
#######################################################################

async def get_song_genre_async(session, song, artist):

    return await asyncio.to_thread(get_song_genre, session, song, artist)

async def batch_get_genres_async(song_list, artist_list, max_concurrency=25):
    """
    Asynchronously process all songs by running your synchronous function in threads.
    """
    semaphore = asyncio.Semaphore(max_concurrency)
    results = [None] * len(song_list)

    # Create ONE shared requests.Session to speed things up
    session = requests.Session()
    session.headers.update({"User-Agent": "SongGenreResearchBot (async wrapper)"})

    async def worker(i, song, artist):
        async with semaphore:
            genres = await get_song_genre_async(session, song, artist)
            results[i] = genres

            if i % 50 == 0:
                print(f"Processed {i}/{len(song_list)}")

    tasks = [
        asyncio.create_task(worker(i, song, artist))
        for i, (song, artist) in enumerate(zip(song_list, artist_list))
    ]

    await asyncio.gather(*tasks)
    return results

