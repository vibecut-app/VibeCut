"""The fifteen kinds of video the engine looks for, and how each is searched.

`queries` are plain search phrases; `duration` is YouTube's own filter
(short < 4 min, medium 4-20, long > 20); `lang` is the language the search
leans to; `yt_category` is YouTube's content category id where one fits
(22 People & Blogs, 26 Howto & Style, 19 Travel & Events, 23 Comedy,
1 Film & Animation, 24 Entertainment). `tags` are this engine's own words
for what such a video is about, used by retrieval.
"""

from __future__ import annotations

CATEGORIES: dict[str, dict] = {
    "college_lifestyle": {"name": "College lifestyle vlogs", "queries": ["college vlog", "university week in my life"],
                          "duration": ["medium", "long"], "lang": "en", "yt_category": "22",
                          "tags": ["college", "campus", "student", "friends", "studying"]},
    "nyc_day": {"name": "NYC day in my life", "queries": ["nyc day in my life", "day in my life new york"],
                "duration": ["medium"], "lang": "en", "yt_category": "22", "tags": ["city", "day_in_life", "walking"]},
    "korean_aesthetic": {"name": "Korean aesthetic vlogs", "queries": ["일상 브이로그", "korean aesthetic vlog"],
                         "duration": ["medium", "long"], "lang": "ko", "yt_category": "22",
                         "tags": ["aesthetic", "home", "details", "quiet", "captions_as_voice"]},
    "japanese_silent": {"name": "Japanese silent vlogs", "queries": ["silent vlog japan", "暮らしのvlog"],
                        "duration": ["medium", "long"], "lang": "ja", "yt_category": "22",
                        "tags": ["silent", "natural_sound", "home", "details", "quiet"]},
    "cinematic_travel": {"name": "Cinematic travel diaries", "queries": ["cinematic travel diary", "travel film"],
                         "duration": ["short", "medium"], "lang": "en", "yt_category": "19",
                         "tags": ["travel", "cinematic", "landscape", "music_led"]},
    "personality": {"name": "Personality-driven creator videos", "queries": ["a week in my life vlog", "vlog chatty"],
                    "duration": ["medium", "long"], "lang": "en", "yt_category": "22",
                    "tags": ["talk_to_camera", "personality", "humor"]},
    "genz_funny": {"name": "Funny Gen Z editing", "queries": ["chaotic vlog", "funny vlog edit"],
                   "duration": ["short", "medium"], "lang": "en", "yt_category": "23",
                   "tags": ["humor", "fast", "text_jokes", "sound_effects"]},
    "fashion_film": {"name": "Fashion films", "queries": ["fashion film", "lookbook film"],
                     "duration": ["short"], "lang": "en", "yt_category": "1", "tags": ["fashion", "outfit", "cinematic"]},
    "dance_bts": {"name": "Dance and performance behind the scenes", "queries": ["dance practice behind the scenes",
                  "rehearsal vlog"], "duration": ["medium"], "lang": "en", "yt_category": "24",
                  "tags": ["dance", "performance", "rehearsal", "music_led"]},
    "student_routine": {"name": "Productive student routines", "queries": ["study vlog", "productive day student"],
                        "duration": ["medium"], "lang": "en", "yt_category": "22",
                        "tags": ["studying", "routine", "student", "desk"]},
    "short_lifestyle": {"name": "Short-form lifestyle content", "queries": ["day in my life #shorts", "mini vlog"],
                        "duration": ["short"], "lang": "en", "yt_category": "22", "tags": ["short_form", "day_in_life"]},
    "editing_tutorials": {"name": "Creator editing tutorials", "queries": ["how i edit my vlogs", "vlog editing tutorial"],
                          "duration": ["medium"], "lang": "en", "yt_category": "26", "tags": ["tutorial", "editing"]},
    "grwm": {"name": "GRWM videos", "queries": ["grwm", "get ready with me chatty"],
             "duration": ["short", "medium"], "lang": "en", "yt_category": "26",
             "tags": ["grwm", "talk_to_camera", "makeup", "outfit"]},
    "friends_social": {"name": "Friends and social-life vlogs", "queries": ["weekend with friends vlog", "friends trip vlog"],
                       "duration": ["medium"], "lang": "en", "yt_category": "22",
                       "tags": ["friends", "laughter", "dialogue", "social"]},
    "food_cafe": {"name": "Food and cafe diaries", "queries": ["cafe vlog", "what i eat in a day aesthetic"],
                  "duration": ["short", "medium"], "lang": "en", "yt_category": "22",
                  "tags": ["food", "cafe", "coffee", "details"]},
}
