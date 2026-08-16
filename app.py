from flask import Flask, render_template, request, redirect, url_for, flash, session
import requests
import os
import json
import base64
import time
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'your-secret-key-change-this')

# YouTube API configuration
YOUTUBE_API_KEY = os.environ.get('YOUTUBE_API_KEY', '')
YOUTUBE_API_BASE = 'https://www.googleapis.com/youtube/v3'

# Admin password (set via environment variable)
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'admin123')

# DigitalOcean API configuration (optional - for automatic updates)
DO_API_TOKEN = os.environ.get('DO_API_TOKEN', '')
DO_APP_ID = os.environ.get('DO_APP_ID', '')

# File to store favorites and watch history (for local development)
FAVORITES_FILE = 'favorites.json'

# ---------------------------------------------------------------------------
# Simple in-memory cache
# ---------------------------------------------------------------------------
_cache = {}
CACHE_TTL = 21600  # 6 hours — channel/playlist data doesn't change minute to minute


def cache_get(key):
    if key in _cache:
        value, timestamp = _cache[key]
        if time.time() - timestamp < CACHE_TTL:
            return value
        del _cache[key]
    return None


def cache_set(key, value):
    _cache[key] = (value, time.time())


# ---------------------------------------------------------------------------
# Favorites / persistence helpers
# ---------------------------------------------------------------------------

def load_favorites():
    """Load favorites and watch history from environment variable or file.

    Playlists/channels come from FAVORITES_DATA when set — that's what admin
    add/remove syncs to DigitalOcean so it survives redeploys. watch_history
    always comes from the local file instead: add_to_watch_history() writes
    there on every video watched but deliberately skips the env-var sync (to
    avoid a redeploy per video), so the file is the only place that's ever
    current.
    """
    favorites = None
    favorites_env = os.environ.get('FAVORITES_DATA')
    if favorites_env:
        try:
            favorites_json = base64.b64decode(favorites_env).decode('utf-8')
            favorites = json.loads(favorites_json)
        except:
            favorites = None

    try:
        with open(FAVORITES_FILE, 'r') as f:
            file_data = json.load(f)
    except:
        file_data = None

    if favorites is not None:
        favorites['watch_history'] = (file_data or {}).get('watch_history', [])
        return favorites

    if file_data is not None:
        return file_data

    return {
        'playlists': [],
        'channels': [],
        'watch_history': []
    }


def update_digitalocean_env_var(favorites):
    """Update FAVORITES_DATA environment variable in DigitalOcean"""
    if not DO_API_TOKEN or not DO_APP_ID:
        favorites_json = json.dumps(favorites)
        favorites_b64 = base64.b64encode(favorites_json.encode('utf-8')).decode('utf-8')
        print(f"\n🔄 FAVORITES_DATA environment variable value:")
        print(f"FAVORITES_DATA={favorites_b64}")
        print("💡 Add this to your DigitalOcean app environment variables")
        return False

    try:
        favorites_json = json.dumps(favorites)
        favorites_b64 = base64.b64encode(favorites_json.encode('utf-8')).decode('utf-8')

        headers = {
            'Authorization': f'Bearer {DO_API_TOKEN}',
            'Content-Type': 'application/json'
        }

        response = requests.get(f'https://api.digitalocean.com/v2/apps/{DO_APP_ID}', headers=headers)
        if response.status_code != 200:
            print(f"❌ Failed to get app spec: {response.status_code}")
            return False

        app_spec = response.json()['app']

        if 'services' in app_spec['spec']:
            for service in app_spec['spec']['services']:
                if 'envs' not in service:
                    service['envs'] = []
                service['envs'] = [env for env in service['envs'] if env.get('key') != 'FAVORITES_DATA']
                service['envs'].append({
                    'key': 'FAVORITES_DATA',
                    'value': favorites_b64,
                    'scope': 'RUN_TIME'
                })

        update_response = requests.put(
            f'https://api.digitalocean.com/v2/apps/{DO_APP_ID}',
            headers=headers,
            json={'spec': app_spec['spec']}
        )

        if update_response.status_code == 200:
            print("✅ Successfully updated DigitalOcean environment variable")
            return True
        else:
            print(f"❌ Failed to update app: {update_response.status_code}")
            return False

    except Exception as e:
        print(f"❌ Error updating DigitalOcean env var: {e}")
        return False


def save_favorites(favorites, sync_remote=True):
    """Save favorites and watch history to file, and optionally sync to DigitalOcean.

    sync_remote=False skips the DO env-var update (which can trigger a redeploy) —
    used for watch-history writes, which happen on every video watched and shouldn't
    each kick off a full app redeploy.
    """
    try:
        with open(FAVORITES_FILE, 'w') as f:
            json.dump(favorites, f, indent=2)
    except Exception as e:
        print(f"Warning: Could not save to file: {e}")

    if sync_remote:
        update_digitalocean_env_var(favorites)
    return favorites


def add_to_watch_history(video_id, video_title=None, channel_title=None, thumbnail=None):
    """Add a video to watch history"""
    favorites = load_favorites()

    if 'watch_history' not in favorites:
        favorites['watch_history'] = []

    if not video_title or not channel_title or not thumbnail:
        try:
            url = f"{YOUTUBE_API_BASE}/videos"
            params = {
                'part': 'snippet',
                'id': video_id,
                'key': YOUTUBE_API_KEY
            }

            response = requests.get(url, params=params)
            if response.status_code == 200:
                data = response.json()
                if data['items']:
                    snippet = data['items'][0]['snippet']
                    video_title = video_title or snippet.get('title', 'Unknown Title')
                    channel_title = channel_title or snippet.get('channelTitle', 'Unknown Channel')
                    thumbnail = thumbnail or snippet.get('thumbnails', {}).get('medium', {}).get('url', '')
        except Exception as e:
            print(f"Error fetching video details: {e}")
            video_title = video_title or 'Unknown Title'
            channel_title = channel_title or 'Unknown Channel'
            thumbnail = thumbnail or ''

    favorites['watch_history'] = [item for item in favorites['watch_history'] if item['id'] != video_id]

    watch_item = {
        'id': video_id,
        'title': video_title,
        'channel': channel_title,
        'thumbnail': thumbnail,
        'description': '',
        'watched_at': datetime.now().isoformat()
    }

    favorites['watch_history'].insert(0, watch_item)
    favorites['watch_history'] = favorites['watch_history'][:50]

    save_favorites(favorites, sync_remote=False)
    print(f"✅ Added to watch history: {video_title}")


def get_recent_videos():
    """Get recently watched videos"""
    favorites = load_favorites()
    return favorites.get('watch_history', [])[:12]


def get_youtube_info(url):
    """Extract channel or playlist info from YouTube URL"""
    if 'playlist?list=' in url:
        playlist_id = url.split('list=')[1].split('&')[0]
        return fetch_playlist_info(playlist_id)
    elif 'channel/' in url:
        channel_id = url.split('channel/')[1].split('/')[0]
        return fetch_channel_info(channel_id)
    elif '@' in url:
        username = url.split('@')[1].split('/')[0]
        return fetch_channel_info_by_username(username)
    return None, "Invalid YouTube URL"


def fetch_playlist_info(playlist_id):
    """Fetch playlist info from YouTube API"""
    url = f"{YOUTUBE_API_BASE}/playlists"
    params = {
        'part': 'snippet',
        'id': playlist_id,
        'key': YOUTUBE_API_KEY
    }

    response = requests.get(url, params=params)
    if response.status_code == 200:
        data = response.json()
        if data['items']:
            item = data['items'][0]
            return {
                'id': playlist_id,
                'title': item['snippet']['title'],
                'description': item['snippet']['description'][:100] + '...' if len(item['snippet']['description']) > 100 else item['snippet']['description']
            }, None
    return None, "Could not fetch playlist info"


def fetch_channel_info_by_username(username):
    """Fetch channel info from YouTube API using @username"""
    url = f"{YOUTUBE_API_BASE}/search"
    params = {
        'part': 'snippet',
        'q': username,
        'type': 'channel',
        'maxResults': 1,
        'key': YOUTUBE_API_KEY
    }

    response = requests.get(url, params=params)
    if response.status_code == 200:
        data = response.json()
        if data['items']:
            channel_id = data['items'][0]['snippet']['channelId']
            return fetch_channel_info(channel_id)

    url = f"{YOUTUBE_API_BASE}/channels"
    params = {
        'part': 'snippet',
        'forUsername': username,
        'key': YOUTUBE_API_KEY
    }

    response = requests.get(url, params=params)
    if response.status_code == 200:
        data = response.json()
        if data['items']:
            item = data['items'][0]
            return {
                'id': item['id'],
                'title': item['snippet']['title'],
                'description': item['snippet']['description'][:100] + '...' if len(item['snippet']['description']) > 100 else item['snippet']['description'],
                'thumbnail': item['snippet']['thumbnails']['medium']['url'] if 'thumbnails' in item['snippet'] else None
            }, None

    return None, f"Could not find channel for @{username}"


def fetch_channel_info(channel_id):
    """Fetch channel info from YouTube API"""
    url = f"{YOUTUBE_API_BASE}/channels"
    params = {
        'part': 'snippet',
        'id': channel_id,
        'key': YOUTUBE_API_KEY
    }

    response = requests.get(url, params=params)
    if response.status_code == 200:
        data = response.json()
        if data['items']:
            item = data['items'][0]
            return {
                'id': channel_id,
                'title': item['snippet']['title'],
                'description': item['snippet']['description'][:100] + '...' if len(item['snippet']['description']) > 100 else item['snippet']['description'],
                'thumbnail': item['snippet']['thumbnails']['medium']['url'] if 'thumbnails' in item['snippet'] else None
            }, None
    return None, "Could not fetch channel info"


# ---------------------------------------------------------------------------
# YouTube API class
# ---------------------------------------------------------------------------

class YouTubeAPI:
    def __init__(self, api_key):
        self.api_key = api_key

    def search_videos(self, query, max_results=20):
        """Search for videos with safe search enabled"""
        url = f"{YOUTUBE_API_BASE}/search"
        params = {
            'part': 'snippet',
            'q': query,
            'type': 'video',
            'safeSearch': 'strict',
            'maxResults': max_results,
            'key': self.api_key
        }

        response = requests.get(url, params=params)
        if response.status_code == 200:
            return response.json()
        return None

    def check_videos_embeddable_batch(self, video_ids):
        """Check embeddability for multiple video IDs in ONE API call.
        Returns dict of {video_id: bool}."""
        if not video_ids:
            return {}

        cache_key = f"embeddable_{'_'.join(sorted(video_ids))}"
        cached = cache_get(cache_key)
        if cached is not None:
            return cached

        url = f"{YOUTUBE_API_BASE}/videos"
        params = {
            'part': 'status',
            'id': ','.join(video_ids),
            'key': self.api_key
        }

        response = requests.get(url, params=params)
        result = {}
        if response.status_code == 200:
            for item in response.json().get('items', []):
                result[item['id']] = item.get('status', {}).get('embeddable', False)

        cache_set(cache_key, result)
        return result

    def get_playlist_thumbnail(self, playlist_id):
        """Get thumbnail from first video in playlist"""
        cache_key = f"playlist_thumb_{playlist_id}"
        cached = cache_get(cache_key)
        if cached:
            return cached

        url = f"{YOUTUBE_API_BASE}/playlistItems"
        params = {
            'part': 'snippet',
            'playlistId': playlist_id,
            'maxResults': 1,
            'key': self.api_key
        }

        response = requests.get(url, params=params)
        if response.status_code == 200:
            data = response.json()
            if data.get('items') and len(data['items']) > 0:
                item = data['items'][0]
                thumbnails = item['snippet'].get('thumbnails', {})
                thumb = (thumbnails.get('medium') or thumbnails.get('default') or thumbnails.get('high') or {}).get('url')
                if thumb:
                    cache_set(cache_key, thumb)
                    return thumb
        return None

    def get_channel_thumbnail(self, channel_id):
        """Get thumbnail from first regular video in channel (not shorts).
        Uses a single search call + one batched contentDetails call."""
        cache_key = f"channel_thumb_{channel_id}"
        cached = cache_get(cache_key)
        if cached:
            return cached

        # Fetch a few candidate videos
        url = f"{YOUTUBE_API_BASE}/search"
        params = {
            'part': 'snippet',
            'channelId': channel_id,
            'type': 'video',
            'order': 'relevance',
            'videoDuration': 'medium',
            'maxResults': 5,
            'key': self.api_key
        }

        response = requests.get(url, params=params)
        if response.status_code != 200 or not response.json().get('items'):
            return None

        items = response.json()['items']
        video_ids = [item['id']['videoId'] for item in items if 'videoId' in item.get('id', {})]
        if not video_ids:
            return None

        # Batch-check durations in a single API call
        durations = self.get_video_durations_batch(video_ids)

        for item in items:
            vid_id = item.get('id', {}).get('videoId')
            if vid_id and self._is_regular_duration(durations.get(vid_id, '')):
                thumbnails = item['snippet'].get('thumbnails', {})
                thumb = (thumbnails.get('medium') or thumbnails.get('default') or thumbnails.get('high') or {}).get('url')
                if thumb:
                    cache_set(cache_key, thumb)
                    return thumb

        # Fallback: first item regardless
        if items:
            thumbnails = items[0]['snippet'].get('thumbnails', {})
            thumb = (thumbnails.get('medium') or thumbnails.get('default') or thumbnails.get('high') or {}).get('url')
            if thumb:
                cache_set(cache_key, thumb)
                return thumb

        return None

    def get_playlist_videos(self, playlist_id, max_results=50):
        """Get videos from a playlist"""
        url = f"{YOUTUBE_API_BASE}/playlistItems"
        params = {
            'part': 'snippet',
            'playlistId': playlist_id,
            'maxResults': max_results,
            'key': self.api_key
        }

        response = requests.get(url, params=params)
        if response.status_code == 200:
            return response.json()
        return None

    def get_channel_playlists(self, channel_id, max_results=50):
        """Get playlists from a channel"""
        url = f"{YOUTUBE_API_BASE}/playlists"
        params = {
            'part': 'snippet',
            'channelId': channel_id,
            'maxResults': max_results,
            'key': self.api_key
        }

        response = requests.get(url, params=params)
        if response.status_code == 200:
            return response.json()
        return None

    # ---------------------------------------------------------------------------
    # Batched duration helpers
    # ---------------------------------------------------------------------------

    def get_video_durations_batch(self, video_ids):
        """Fetch contentDetails for multiple video IDs in ONE API call.
        Returns dict of {video_id: duration_string}."""
        if not video_ids:
            return {}

        cache_key = f"durations_{'_'.join(sorted(video_ids))}"
        cached = cache_get(cache_key)
        if cached:
            return cached

        url = f"{YOUTUBE_API_BASE}/videos"
        params = {
            'part': 'contentDetails',
            'id': ','.join(video_ids),
            'key': self.api_key
        }

        response = requests.get(url, params=params)
        result = {}
        if response.status_code == 200:
            for item in response.json().get('items', []):
                vid_id = item['id']
                duration = item.get('contentDetails', {}).get('duration', '')
                result[vid_id] = duration

        cache_set(cache_key, result)
        return result

    def _is_regular_duration(self, duration):
        """Return True if the ISO 8601 duration is longer than 65 seconds."""
        import re
        if not duration.startswith('PT'):
            return True  # can't parse, assume regular

        hours = int(m.group(1)) if (m := re.search(r'(\d+)H', duration)) else 0
        minutes = int(m.group(1)) if (m := re.search(r'(\d+)M', duration)) else 0
        seconds = int(m.group(1)) if (m := re.search(r'(\d+)S', duration)) else 0
        total = hours * 3600 + minutes * 60 + seconds

        if total <= 65:
            print(f"🚫 Detected short video: {total}s")
        return total > 65

    def get_channel_videos_recent_fast(self, channel_id, max_results=20, page_token=None):
        """Get recent non-short videos using a single batched duration check."""
        cache_key = f"channel_videos_{channel_id}_{page_token or 'first'}"
        cached = cache_get(cache_key)
        if cached:
            return cached

        url = f"{YOUTUBE_API_BASE}/search"
        params = {
            'part': 'snippet',
            'channelId': channel_id,
            'type': 'video',
            'order': 'date',
            'videoDuration': 'medium',
            'maxResults': max_results,
            'key': self.api_key
        }
        if page_token:
            params['pageToken'] = page_token

        response = requests.get(url, params=params)
        if response.status_code != 200:
            return None

        data = response.json()
        items = data.get('items', [])

        if items:
            video_ids = [item['id']['videoId'] for item in items if 'videoId' in item.get('id', {})]
            durations = self.get_video_durations_batch(video_ids)

            filtered = [
                item for item in items
                if self._is_regular_duration(durations.get(item.get('id', {}).get('videoId', ''), ''))
            ]
            data['items'] = filtered

        cache_set(cache_key, data)
        return data

    # Keep the old methods for compatibility but they now delegate to the fast version
    def get_channel_videos_recent(self, channel_id, max_results=50):
        return self.get_channel_videos_recent_fast(channel_id, max_results=max_results)

    def get_channel_videos(self, channel_id, max_results=50):
        return self.get_channel_videos_recent_fast(channel_id, max_results=max_results)

    def get_video_details(self, video_id):
        """Get detailed video info including duration (single video)"""
        durations = self.get_video_durations_batch([video_id])
        if video_id in durations:
            return {'contentDetails': {'duration': durations[video_id]}}
        return None

    def is_regular_video(self, video_details):
        duration = video_details.get('contentDetails', {}).get('duration', '')
        return self._is_regular_duration(duration)


# Initialize YouTube API
youtube = YouTubeAPI(YOUTUBE_API_KEY)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route('/')
def home():
    """Main page with family favorites and recently watched videos"""
    favorites = load_favorites()
    needs_save = False

    # Add thumbnails to playlists — persist so we don't re-fetch next time
    for playlist in favorites['playlists']:
        if not playlist.get('thumbnail'):
            print(f"🔍 Fetching thumbnail for playlist: {playlist['title']}")
            thumb = youtube.get_playlist_thumbnail(playlist['id'])
            print(f"📸 Got playlist thumbnail URL: {thumb}")
            if thumb:
                playlist['thumbnail'] = thumb
                needs_save = True

    # Add video thumbnails to channels — persist so we don't re-fetch next time
    for channel in favorites['channels']:
        if not channel.get('video_thumbnail'):
            print(f"🔍 Fetching video thumbnail for channel: {channel['title']}")
            thumb = youtube.get_channel_thumbnail(channel['id'])
            print(f"📸 Got channel video thumbnail URL: {thumb}")
            if thumb:
                channel['video_thumbnail'] = thumb
                needs_save = True

    if needs_save:
        save_favorites(favorites)

    watch_history = favorites.get('watch_history', [])
    recent_videos = watch_history[:10]
    total_recent_videos = len(watch_history)

    print(f"📺 Found {len(recent_videos)} recent videos for home page")

    has_bedtime_channels = any(c.get('bedtime') for c in favorites['channels'])

    return render_template('index.html',
                           playlists=favorites['playlists'],
                           channels=favorites['channels'],
                           recent_videos=recent_videos,
                           total_recent_videos=total_recent_videos,
                           has_bedtime_channels=has_bedtime_channels)


@app.route('/bedtime')
def bedtime():
    """Bedtime TV — a calmer subset of the favorite channels"""
    favorites = load_favorites()
    bedtime_channels = [c for c in favorites['channels'] if c.get('bedtime')]
    return render_template('bedtime.html', channels=bedtime_channels)


@app.route('/recent')
def recent():
    """Full watch history page"""
    favorites = load_favorites()
    watch_history = favorites.get('watch_history', [])
    return render_template('recent.html', recent_videos=watch_history)


@app.route('/admin')
def admin():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    favorites = load_favorites()
    return render_template('admin.html',
                           playlists=favorites['playlists'],
                           channels=favorites['channels'])


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        password = request.form.get('password')
        if password == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            flash('Logged in successfully!', 'success')
            return redirect(url_for('admin'))
        else:
            flash('Invalid password', 'error')
    return render_template('admin_login.html')


@app.route('/admin/export')
def admin_export():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    favorites = load_favorites()
    favorites_json = json.dumps(favorites)
    favorites_b64 = base64.b64encode(favorites_json.encode('utf-8')).decode('utf-8')
    return render_template('admin_export.html', favorites_data=favorites_b64)


@app.route('/admin/history')
def admin_history():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    favorites = load_favorites()
    watch_history = favorites.get('watch_history', [])
    return render_template('admin_history.html', watch_history=watch_history)


@app.route('/admin/history/clear')
def admin_clear_history():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    favorites = load_favorites()
    favorites['watch_history'] = []
    save_favorites(favorites)
    flash('Watch history cleared', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/history/remove/<video_id>')
def admin_remove_from_history(video_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    favorites = load_favorites()
    favorites['watch_history'] = [item for item in favorites.get('watch_history', []) if item['id'] != video_id]
    save_favorites(favorites)
    flash('Video removed from history', 'success')
    return redirect(url_for('admin_history'))


@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    flash('Logged out successfully!', 'success')
    return redirect(url_for('home'))


@app.route('/admin/add', methods=['POST'])
def admin_add():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    url = request.form.get('url', '').strip()
    if not url:
        flash('Please enter a YouTube URL', 'error')
        return redirect(url_for('admin'))

    if 'playlist?list=' in url:
        flash('Playlists are no longer supported — please add a channel URL instead', 'error')
        return redirect(url_for('admin'))

    info, error = get_youtube_info(url)
    if error:
        flash(error, 'error')
        return redirect(url_for('admin'))

    favorites = load_favorites()

    if any(c['id'] == info['id'] for c in favorites['channels']):
        flash('Channel already exists!', 'error')
    else:
        favorites['channels'].append(info)
        save_favorites(favorites)
        flash(f'Added channel: {info["title"]}', 'success')
        if DO_API_TOKEN and DO_APP_ID:
            flash('Automatically updating environment variables...', 'info')
        else:
            flash('Remember to update your FAVORITES_DATA environment variable to make this permanent.', 'warning')

    return redirect(url_for('admin'))


@app.route('/admin/remove/<item_type>/<item_id>')
def admin_remove(item_type, item_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    favorites = load_favorites()

    if item_type == 'playlist':
        favorites['playlists'] = [p for p in favorites['playlists'] if p['id'] != item_id]
        flash('Playlist removed', 'success')
    elif item_type == 'channel':
        favorites['channels'] = [c for c in favorites['channels'] if c['id'] != item_id]
        flash('Channel removed', 'success')

    save_favorites(favorites)

    if DO_API_TOKEN and DO_APP_ID:
        flash('Automatically updating environment variables...', 'info')
    else:
        flash('Remember to update your FAVORITES_DATA environment variable.', 'warning')

    return redirect(url_for('admin'))


@app.route('/admin/toggle_bedtime/<channel_id>', methods=['POST'])
def admin_toggle_bedtime(channel_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    favorites = load_favorites()
    for channel in favorites['channels']:
        if channel['id'] == channel_id:
            channel['bedtime'] = not channel.get('bedtime')
            break

    save_favorites(favorites)

    if DO_API_TOKEN and DO_APP_ID:
        flash('Automatically updating environment variables...', 'info')
    else:
        flash('Remember to update your FAVORITES_DATA environment variable.', 'warning')

    return redirect(url_for('admin'))


@app.route('/admin/reorder/channel/<channel_id>/<direction>')
def admin_reorder_channel(channel_id, direction):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    favorites = load_favorites()
    channels = favorites['channels']
    index = next((i for i, c in enumerate(channels) if c['id'] == channel_id), None)

    if index is not None:
        swap_index = index - 1 if direction == 'up' else index + 1
        if 0 <= swap_index < len(channels):
            channels[index], channels[swap_index] = channels[swap_index], channels[index]
            save_favorites(favorites)

            if DO_API_TOKEN and DO_APP_ID:
                flash('Automatically updating environment variables...', 'info')
            else:
                flash('Remember to update your FAVORITES_DATA environment variable.', 'warning')

    return redirect(url_for('admin'))


@app.route('/search')
def search():
    query = request.args.get('q', '')
    if not query:
        return render_template('search.html', videos=[], query='')

    try:
        results = youtube.search_videos(query)
        videos = []

        if results and 'items' in results:
            for item in results['items']:
                if 'id' in item and isinstance(item['id'], dict) and 'videoId' in item['id']:
                    video_id = item['id']['videoId']
                    snippet = item.get('snippet', {})

                    video = {
                        'id': video_id,
                        'title': snippet.get('title', 'No title'),
                        'channel': snippet.get('channelTitle', 'Unknown Channel'),
                        'thumbnail': snippet.get('thumbnails', {}).get('medium', {}).get('url', ''),
                        'description': snippet.get('description', '')[:100] + '...' if snippet.get('description', '') else 'No description'
                    }
                    videos.append(video)

        return render_template('search.html', videos=videos, query=query)

    except Exception as e:
        error_message = f"Search error: {str(e)}"
        return render_template('search.html', videos=[], query=query, error=error_message)


@app.route('/playlist/<playlist_id>')
def playlist(playlist_id):
    favorites = load_favorites()

    playlist_title = "Playlist"
    for pl in favorites['playlists']:
        if pl['id'] == playlist_id:
            playlist_title = pl['title']
            break

    results = youtube.get_playlist_videos(playlist_id)
    videos = []

    if results and 'items' in results:
        # Collect video IDs first, then batch-check embeddability in ONE API call
        candidate_ids = []
        item_map = {}
        for item in results['items']:
            if ('snippet' in item and
                    'resourceId' in item['snippet'] and
                    'videoId' in item['snippet']['resourceId']):
                vid_id = item['snippet']['resourceId']['videoId']
                if vid_id and item['snippet']['title'] != 'Deleted video':
                    candidate_ids.append(vid_id)
                    item_map[vid_id] = item

        embeddable = youtube.check_videos_embeddable_batch(candidate_ids)

        for vid_id in candidate_ids:
            item = item_map[vid_id]
            if embeddable.get(vid_id):
                print(f"🎵 Found embeddable playlist video: {vid_id} - {item['snippet']['title']}")
                video = {
                    'id': vid_id,
                    'title': item['snippet']['title'],
                    'channel': item['snippet'].get('channelTitle', 'Unknown Channel'),
                    'thumbnail': item['snippet']['thumbnails']['medium']['url'] if 'thumbnails' in item['snippet'] else '',
                    'description': item['snippet']['description'][:100] + '...' if len(item['snippet']['description']) > 100 else item['snippet']['description']
                }
                videos.append(video)
            else:
                print(f"⚠️ Skipping non-embeddable video: {vid_id} - {item['snippet']['title']}")

    return render_template('playlist.html', videos=videos, playlist_title=playlist_title)


@app.route('/channel/<channel_id>')
@app.route('/channel/<channel_id>/<tab>')
def channel(channel_id, tab='videos'):
    favorites = load_favorites()
    page_token = request.args.get('pageToken')

    channel_title = "Channel"
    for ch in favorites['channels']:
        if ch['id'] == channel_id:
            channel_title = ch['title']
            break

    videos = []
    playlists = []
    next_page_token = None

    if tab == 'playlists':
        results = youtube.get_channel_playlists(channel_id)
        if results and 'items' in results:
            for item in results['items']:
                pl = {
                    'id': item['id'],
                    'title': item['snippet']['title'],
                    'description': item['snippet']['description'][:100] + '...' if len(item['snippet']['description']) > 100 else item['snippet']['description'],
                    'thumbnail': item['snippet']['thumbnails']['medium']['url'] if 'thumbnails' in item['snippet'] else ''
                }
                playlists.append(pl)
    else:
        results = youtube.get_channel_videos_recent_fast(channel_id, page_token=page_token)
        if results:
            next_page_token = results.get('nextPageToken')

            if 'items' in results:
                for item in results['items']:
                    if ('snippet' in item and
                            'id' in item and
                            'videoId' in item['id']):
                        vid_id = item['id']['videoId']
                        if vid_id and item['snippet']['title'] != 'Deleted video':
                            video = {
                                'id': vid_id,
                                'title': item['snippet']['title'],
                                'channel': item['snippet'].get('channelTitle', 'Unknown Channel'),
                                'thumbnail': item['snippet']['thumbnails']['medium']['url'] if 'thumbnails' in item['snippet'] else '',
                                'description': item['snippet']['description'][:100] + '...' if len(item['snippet']['description']) > 100 else item['snippet']['description']
                            }
                            videos.append(video)

    return render_template('channel.html',
                           videos=videos,
                           playlists=playlists,
                           channel_title=channel_title,
                           channel_id=channel_id,
                           current_tab=tab,
                           has_more=bool(next_page_token),
                           next_page_token=next_page_token)


@app.route('/watch/<video_id>')
def watch(video_id):
    video_id = video_id.strip()

    if not video_id or len(video_id) != 11:
        flash(f'Invalid video ID: {video_id}', 'error')
        return redirect(url_for('home'))

    add_to_watch_history(video_id)
    print(f"🎬 Playing video ID: {video_id}")
    return render_template('watch.html', video_id=video_id)


@app.route('/api/watched/<video_id>', methods=['POST'])
def api_watched(video_id):
    """Logs a video as watched without leaving the page — used when a video
    is played inline (expanded in place) instead of navigating to /watch."""
    video_id = video_id.strip()
    if not video_id or len(video_id) != 11:
        return {'ok': False}, 400

    add_to_watch_history(video_id)
    return {'ok': True}


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=False, host='0.0.0.0', port=port)
