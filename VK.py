import logging
import yt_dlp
from fastapi import FastAPI, HTTPException, Request # Добавили Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import uvicorn
import requests
import base64

APP_PORT = 8000 

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

YDL_OPTS = {
    'format': 'http_mp3_128/bestaudio[protocol^=http]/best',
    'noplaylist': True,
    'quiet': True,
    'skip_download': True,
}

@app.get("/search_vk_music")
async def search_music(q: str, request: Request): # Добавили request сюда
    logger.info(f"Поиск в SoundCloud по запросу: {q}")
    tracks = []
    
    # Автоматически получаем адрес нашего сервера (локальный или в интернете)
    base_url = str(request.base_url).rstrip('/')
    
    try:
        with yt_dlp.YoutubeDL(YDL_OPTS) as ydl:
            search_query = f"scsearch15:{q}"
            info = ydl.extract_info(search_query, download=False)
            
            for entry in info.get('entries', []):
                if not entry: continue
                
                original_url = entry.get('webpage_url')
                encoded_url = base64.urlsafe_b64encode(original_url.encode()).decode()

                tracks.append({
                    "id": encoded_url,
                    "artist": entry.get('uploader', 'SoundCloud Artist'),
                    "title": entry.get('title', 'Без названия'),
                    "duration": entry.get('duration', 0),
                    # Ссылка теперь формируется динамически!
                    "url": f"{base_url}/stream_vk_music/{encoded_url}"
                })
                
        logger.info(f"Найдено {len(tracks)} треков.")
        return {"status": "success", "tracks": tracks}
    except Exception as e:
        logger.error(f"Ошибка поиска: {e}")
        return {"status": "error", "message": "Ошибка поиска"}

@app.get("/stream_vk_music/{encoded_url}")
async def stream_music(encoded_url: str):
    try:
        original_url = base64.urlsafe_b64decode(encoded_url).decode()
        logger.info(f"Запрос на стриминг: {original_url}")
        
        with yt_dlp.YoutubeDL(YDL_OPTS) as ydl:
            info = ydl.extract_info(original_url, download=False)
            audio_url = info['url']
            ydl_headers = info.get('http_headers', {})

        r = requests.get(audio_url, headers=ydl_headers, stream=True)
        r.raise_for_status()
        file_size = r.headers.get('Content-Length')

        def iterfile():
            try:
                for chunk in r.iter_content(chunk_size=1024 * 64):
                    yield chunk
            finally:
                r.close()

        headers = {"Accept-Ranges": "bytes", "Content-Type": "audio/mpeg"}
        if file_size:
            headers["Content-Length"] = file_size

        return StreamingResponse(iterfile(), headers=headers)
            
    except Exception as e:
        logger.error(f"Ошибка стриминга: {e}")
        raise HTTPException(status_code=500, detail="Ошибка воспроизведения")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=APP_PORT)
