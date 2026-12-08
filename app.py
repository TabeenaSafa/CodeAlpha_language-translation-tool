"""Language Translation Tool - Flask version.

Flow: browser (HTML/JS) -> Flask /translate -> translation API -> JSON back.

Goal: correct translation for ANY pair in the list below - 146
languages, not just English <-> Tamil. No single free service covers
every language perfectly, so this app routes each pair:

  1) DeepL (free Developer key, 1,000,000 chars total) - best
     quality for the ~115 languages it supports. Get a key at
     https://www.deepl.com/pro#developer and put it in .env as
     DEEPL_API_KEY=...  If signup asks for a card, stop and tell Muse.
     DeepL target "EN" is invalid - it must be EN-US/EN-GB, and
     "PT" must be PT-BR/PT-PT. This code handles that.
  2) Google Translate via deep-translator (no key) - covers 133 of
     the languages here, correct when it works, but rate-limited per
     shared IP on college Wi-Fi (TooManyRequests).
  3) LibreTranslate - PAID key only ($29/month, no free trial).
     Only used if you ever set LIBRETRANSLATE_API_KEY. Do NOT buy one.
  4) MyMemory (no key) - last resort only. It is a translation
     memory, not a real translator, so short words often come back
     wrong ("hello" -> "vannakam", "good morning" -> "n8").

If a provider does not support a language, it is skipped and the
next provider is tried - the app never returns a wrong answer just
because the first provider rejected the pair.

Auto-detect ("Detect Language") is done by DeepL / Google
themselves, not by langdetect: langdetect only knows 55 languages
and wrongly guesses Dutch for the single word "hello". langdetect
is kept only as a hint for the two providers that need an explicit
source language (LibreTranslate, MyMemory), and for labelling a
Google auto-detected result.

Language lists checked 2026-12-08:
  - DeepL supported languages: DeepL Help Center + Wikipedia
    "DeepL Translator" (Nov 2025 list, ~105 languages). Note: DeepL
    does NOT support Kannada, so Kannada is Google-only here - the
    old 33-language version wrongly listed it as DeepL-supported.
  - Google codes: verified against deep-translator's own list
    (GoogleTranslator().get_supported_languages(), 133 languages).

Adding a language is one line in LANGUAGES, plus one line in
GOOGLE_ONLY or DEEPL_ONLY below if only one provider has it.

Run:
    pip install -r requirements.txt
    python app.py
    Open http://127.0.0.1:5000/
"""
import os

from flask import Flask, render_template, request, jsonify
import requests
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

API_URL = "https://api.mymemory.translated.net/get"
MYMEMORY_EMAIL = os.environ.get("MYMEMORY_EMAIL", "").strip()
DEEPL_API_KEY = os.environ.get("DEEPL_API_KEY", "").strip()
DEEPL_API_URL = "https://api-free.deepl.com/v2/translate"
LIBRETRANSLATE_API_KEY = os.environ.get("LIBRETRANSLATE_API_KEY", "").strip()
LIBRETRANSLATE_URL = os.environ.get(
    "LIBRETRANSLATE_URL", "https://libretranslate.com/translate"
).strip()

# 146 languages, alphabetical by name. The key is the code the app
# and the dropdowns use. Most keys are the ISO code Google and DeepL
# both use; the exceptions live in GOOGLE_CODE / deepl_*_code below.
# Chinese is split: zh-CN (simplified) and zh-TW (traditional).
# Tagalog is labelled "Filipino (Tagalog)" - same language, code tl.
LANGUAGES = {
    "ace": "Acehnese",
    "af": "Afrikaans",
    "sq": "Albanian",
    "am": "Amharic",
    "ar": "Arabic",
    "an": "Aragonese",
    "hy": "Armenian",
    "as": "Assamese",
    "ay": "Aymara",
    "az": "Azerbaijani",
    "bm": "Bambara",
    "ba": "Bashkir",
    "eu": "Basque",
    "be": "Belarusian",
    "bn": "Bengali",
    "bho": "Bhojpuri",
    "bs": "Bosnian",
    "br": "Breton",
    "bg": "Bulgarian",
    "my": "Burmese",
    "yue": "Cantonese",
    "ca": "Catalan",
    "ceb": "Cebuano",
    "ny": "Chichewa",
    "zh-CN": "Chinese (Simplified)",
    "zh-TW": "Chinese (Traditional)",
    "co": "Corsican",
    "hr": "Croatian",
    "cs": "Czech",
    "da": "Danish",
    "prs": "Dari",
    "dv": "Dhivehi",
    "doi": "Dogri",
    "nl": "Dutch",
    "en": "English",
    "eo": "Esperanto",
    "et": "Estonian",
    "ee": "Ewe",
    "tl": "Filipino (Tagalog)",
    "fi": "Finnish",
    "fr": "French",
    "fy": "Frisian",
    "gl": "Galician",
    "ka": "Georgian",
    "de": "German",
    "el": "Greek",
    "gn": "Guarani",
    "gu": "Gujarati",
    "ht": "Haitian Creole",
    "ha": "Hausa",
    "haw": "Hawaiian",
    "he": "Hebrew",
    "hi": "Hindi",
    "hmn": "Hmong",
    "hu": "Hungarian",
    "is": "Icelandic",
    "ig": "Igbo",
    "ilo": "Ilocano",
    "id": "Indonesian",
    "ga": "Irish",
    "it": "Italian",
    "ja": "Japanese",
    "jw": "Javanese",
    "kn": "Kannada",
    "pam": "Kapampangan",
    "kk": "Kazakh",
    "km": "Khmer",
    "rw": "Kinyarwanda",
    "gom": "Konkani",
    "ko": "Korean",
    "kri": "Krio",
    "ku": "Kurdish (Kurmanji)",
    "ckb": "Kurdish (Sorani)",
    "ky": "Kyrgyz",
    "lo": "Lao",
    "la": "Latin",
    "lv": "Latvian",
    "ln": "Lingala",
    "lt": "Lithuanian",
    "lmo": "Lombard",
    "lg": "Luganda",
    "lb": "Luxembourgish",
    "mk": "Macedonian",
    "mai": "Maithili",
    "mg": "Malagasy",
    "ms": "Malay",
    "ml": "Malayalam",
    "mt": "Maltese",
    "mi": "Maori",
    "mr": "Marathi",
    "mni-Mtei": "Meiteilon (Manipuri)",
    "lus": "Mizo",
    "mn": "Mongolian",
    "ne": "Nepali",
    "nb": "Norwegian (Bokmal)",
    "oc": "Occitan",
    "or": "Odia",
    "om": "Oromo",
    "pag": "Pangasinan",
    "ps": "Pashto",
    "fa": "Persian",
    "pl": "Polish",
    "pt": "Portuguese",
    "pa": "Punjabi",
    "qu": "Quechua",
    "ro": "Romanian",
    "ru": "Russian",
    "sm": "Samoan",
    "sa": "Sanskrit",
    "gd": "Scots Gaelic",
    "nso": "Sepedi",
    "sr": "Serbian",
    "st": "Sesotho",
    "sn": "Shona",
    "scn": "Sicilian",
    "sd": "Sindhi",
    "si": "Sinhala",
    "sk": "Slovak",
    "sl": "Slovenian",
    "so": "Somali",
    "es": "Spanish",
    "su": "Sundanese",
    "sw": "Swahili",
    "sv": "Swedish",
    "tg": "Tajik",
    "ta": "Tamil",
    "tt": "Tatar",
    "te": "Telugu",
    "th": "Thai",
    "ti": "Tigrinya",
    "ts": "Tsonga",
    "tn": "Tswana",
    "tr": "Turkish",
    "tk": "Turkmen",
    "ak": "Twi",
    "uk": "Ukrainian",
    "ur": "Urdu",
    "ug": "Uyghur",
    "uz": "Uzbek",
    "vi": "Vietnamese",
    "cy": "Welsh",
    "wo": "Wolof",
    "xh": "Xhosa",
    "yi": "Yiddish",
    "yo": "Yoruba",
    "zu": "Zulu",
}

# Languages Google (deep-translator) supports but DeepL does not,
# so DeepL is skipped for them and Google does the work. Includes
# Kannada: DeepL has no Kannada, the old version listed it wrongly.
GOOGLE_ONLY = {
    "am", "bm", "co", "dv", "doi", "ee", "fy", "haw", "hmn", "ilo",
    "kn", "kri", "lg", "lus", "mni-Mtei", "ny", "rw", "sm", "gd",
    "nso", "sn", "sd", "si", "so", "ti", "ak", "ug", "yo", "or",
    "km", "lo",
}

# Languages DeepL supports but deep-translator's Google list does
# not, so Google is skipped for them and DeepL does the work.
DEEPL_ONLY = {
    "ace", "an", "ba", "br", "yue", "prs", "lmo", "oc", "pag",
    "scn", "tn", "wo", "pam",
}

# DeepL supports every language here except the GOOGLE_ONLY set.
DEEPL_SUPPORTED = set(LANGUAGES) - GOOGLE_ONLY

# deep-translator's Google codes differ from the app key for two
# languages only: Hebrew is 'iw' (not 'he') and Norwegian is 'no'
# (not 'nb'). Every other key is passed through unchanged.
GOOGLE_CODE = {"he": "iw", "nb": "no"}


def deepl_source_code(code):
    """DeepL source code. EN is fine as a source; ZH is simplified
    Chinese, ZH-HANT is traditional Chinese."""
    if code == "zh-CN":
        return "ZH"
    if code == "zh-TW":
        return "ZH-HANT"
    return code.upper()


def deepl_target_code(code):
    """DeepL target code: EN/PT/ZH need a variant, the rest are plain
    uppercase ISO codes."""
    if code == "en":
        return "EN-US"
    if code == "pt":
        return "PT-BR"
    if code == "zh-CN":
        return "ZH"
    if code == "zh-TW":
        return "ZH-HANT"
    return code.upper()


# DeepL code -> app key, so an auto-detected source can be named
# in the reply (e.g. DeepL returns "ZH" -> "zh-CN").
_DEEPL_CODE_TO_KEY = {}
for _key in sorted(DEEPL_SUPPORTED):
    _DEEPL_CODE_TO_KEY.setdefault(deepl_source_code(_key), _key)
    _DEEPL_CODE_TO_KEY.setdefault(deepl_target_code(_key), _key)


def google_code(code):
    """deep-translator Google code for an app key."""
    return GOOGLE_CODE.get(code, code)


def libre_code(code):
    """LibreTranslate uses 'zh', not 'zh-CN' / 'zh-TW'."""
    if code in ("zh-CN", "zh-TW"):
        return "zh"
    return code


def detect_language_hint(text):
    """Best-effort guess with langdetect, or None. Only a hint: it
    knows 55 languages and mis-detects short words, so it is never
    used for the DeepL/Google path - those detect natively."""
    try:
        from langdetect import detect, LangDetectException

        try:
            raw = detect(text)
        except LangDetectException:
            return None
    except ImportError:
        return None
    raw = str(raw).lower().replace("_", "-")
    if raw in ("zh-cn", "zh-tw", "zh"):
        return "zh-CN"
    if raw in LANGUAGES:
        return raw
    return None


def try_deepl(text, source, target):
    """Return (translated_text, detected_key, error_message).
    detected_key is the app key DeepL detected when source is 'auto',
    else None. Exactly one of translated_text / error_message is set.
    If source is 'auto', source_lang is left out and DeepL detects."""
    if not DEEPL_API_KEY:
        return None, None, "No DeepL API key set."
    if source != "auto" and (
        source not in DEEPL_SUPPORTED or target not in DEEPL_SUPPORTED
    ):
        return None, None, "DeepL does not support this language pair."
    if target not in DEEPL_SUPPORTED:
        return None, None, "DeepL does not support this language pair."
    payload = {
        "text": text,
        "target_lang": deepl_target_code(target),
    }
    if source != "auto":
        payload["source_lang"] = deepl_source_code(source)
    headers = {
        "Authorization": f"DeepL-Auth-Key {DEEPL_API_KEY}",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    resp = requests.post(DEEPL_API_URL, headers=headers, data=payload, timeout=20)
    if resp.status_code == 403:
        return None, None, "DeepL key rejected (403). Check the key, and use a free Developer-plan key with the api-free host."
    if resp.status_code == 456:
        return None, None, "DeepL free character limit used up (456)."
    resp.raise_for_status()
    result = resp.json()
    translations = result.get("translations") or []
    if not translations:
        return None, None, f"DeepL returned no translation: {result}"
    translated = str(translations[0].get("text", "")).strip()
    if not translated:
        return None, None, f"DeepL returned no translation: {result}"
    detected = None
    if source == "auto":
        raw_detected = str(translations[0].get("detected_source_lang", "")).strip()
        detected = _DEEPL_CODE_TO_KEY.get(raw_detected)
    return translated, detected, None


def try_libretranslate(text, source, target):
    """Return (translated_text, error_message). One is None."""
    if not LIBRETRANSLATE_API_KEY:
        return None, "No LibreTranslate API key set (paid only)."
    payload = {
        "q": text,
        "source": libre_code(source),
        "target": libre_code(target),
        "format": "text",
        "api_key": LIBRETRANSLATE_API_KEY,
    }
    resp = requests.post(LIBRETRANSLATE_URL, json=payload, timeout=20)
    resp.raise_for_status()
    result = resp.json()
    translated = str(result.get("translatedText", "")).strip()
    if not translated:
        return None, f"LibreTranslate returned no translation: {result}"
    return translated, None


def try_mymemory(text, source, target):
    """Return (translated_text, error_message). One is None."""
    params = {"q": text, "langpair": f"{source}|{target}", "mt": "1"}
    if MYMEMORY_EMAIL:
        params["de"] = MYMEMORY_EMAIL
    resp = requests.get(API_URL, params=params, timeout=20)
    resp.raise_for_status()
    result = resp.json()
    if result.get("responseStatus") == 429 or result.get("quotaFinished"):
        return None, "MyMemory daily free limit reached."
    if result.get("responseStatus") != 200:
        return None, str(result.get("responseDetails", "MyMemory returned an error."))
    translated = str(result.get("responseData", {}).get("translatedText", "")).strip()
    if not translated or translated.startswith("MYMEMORY WARNING"):
        return None, "MyMemory daily free limit reached."
    return translated, None


def try_google(text, source, target):
    """Return (translated_text, error_message). One is None.
    source 'auto' is passed straight through - Google detects."""
    if source != "auto" and source in DEEPL_ONLY:
        return None, "Google does not support this language."
    if target in DEEPL_ONLY:
        return None, "Google does not support this language."
    try:
        from deep_translator import GoogleTranslator
    except ImportError:
        return None, "Google fallback is not installed (deep-translator)."
    google_source = "auto" if source == "auto" else google_code(source)
    translated = GoogleTranslator(
        source=google_source, target=google_code(target)
    ).translate(text)
    if not translated:
        return None, "Google returned no translation."
    return translated, None


@app.route("/")
def home():
    return render_template("index.html", languages=LANGUAGES)


@app.route("/health")
def health():
    """Health check for Render / hosting: no API key needed."""
    return jsonify({"status": "ok"})


@app.route("/translate", methods=["POST"])
def translate():
    try:
        data = request.get_json(silent=True) or {}
        text = str(data.get("text", "")).strip()
        source = data.get("source", "auto")
        target = data.get("target", "ta")

        if not text:
            return jsonify({"success": False, "error": "Please enter some text."}), 400
        if target not in LANGUAGES:
            return jsonify({"success": False, "error": "Invalid target language."}), 400
        if source != "auto" and source not in LANGUAGES:
            return jsonify({"success": False, "error": "Invalid source language."}), 400
        if len(text.encode("utf-8")) > 450:
            return jsonify({"success": False, "error": "Text is too long. Keep it under 450 bytes."}), 400

        if source != "auto" and source == target:
            return jsonify({"success": True, "translated_text": text, "detected_language": LANGUAGES[source]})

        errors = {}
        detected_key = None if source == "auto" else source

        # 1) DeepL with your own free Developer key (correct, personal quota).
        #    Auto-detect is native: source_lang is left out.
        translated, deepl_detected, err = None, None, None
        try:
            translated, deepl_detected, err = try_deepl(text, source, target)
        except requests.exceptions.Timeout:
            err = "DeepL timed out."
        except requests.exceptions.RequestException as exc:
            err = f"Could not connect to DeepL: {exc}"
        errors["DeepL"] = err
        if translated:
            if deepl_detected:
                detected_key = deepl_detected
            return jsonify({
                "success": True, "translated_text": translated,
                "detected_language": LANGUAGES.get(detected_key, "Auto-detected"),
                "target_language": LANGUAGES[target], "provider": "DeepL",
            })

        # 2) Google (correct when it works, rate-limited on shared Wi-Fi).
        translated, err = None, None
        try:
            translated, err = try_google(text, source, target)
        except Exception as exc:
            err = str(exc) or "Google translation failed."
        errors["Google"] = err
        if translated:
            if detected_key is None:
                detected_key = detect_language_hint(text)
            return jsonify({
                "success": True, "translated_text": translated,
                "detected_language": LANGUAGES.get(detected_key, "Auto-detected"),
                "target_language": LANGUAGES[target], "provider": "Google",
            })

        # LibreTranslate and MyMemory need an explicit source language.
        # For auto-detect, guess with langdetect; if it cannot guess,
        # both are skipped with a clear message instead of a wrong call.
        concrete_source = source
        if source == "auto":
            concrete_source = detect_language_hint(text)
            if not concrete_source:
                errors["LibreTranslate"] = "Source language unknown (auto-detect needs DeepL or Google for this text)."
                errors["MyMemory"] = "Source language unknown (auto-detect needs DeepL or Google for this text)."
                concrete_source = None

        if concrete_source:
            # 3) LibreTranslate -- PAID key only.
            translated, err = None, None
            try:
                translated, err = try_libretranslate(text, concrete_source, target)
            except requests.exceptions.Timeout:
                err = "LibreTranslate timed out."
            except requests.exceptions.RequestException as exc:
                err = f"Could not connect to LibreTranslate: {exc}"
            errors["LibreTranslate"] = err
            if translated:
                return jsonify({
                    "success": True, "translated_text": translated,
                    "detected_language": LANGUAGES[concrete_source],
                    "target_language": LANGUAGES[target], "provider": "LibreTranslate",
                })

            # 4) MyMemory, last resort only: often wrong for short words.
            translated, err = None, None
            try:
                translated, err = try_mymemory(text, concrete_source, target)
            except requests.exceptions.Timeout:
                err = "MyMemory timed out."
            except requests.exceptions.RequestException:
                err = "Could not connect to MyMemory."
            errors["MyMemory"] = err
            if translated:
                return jsonify({
                    "success": True, "translated_text": translated,
                    "detected_language": LANGUAGES[concrete_source],
                    "target_language": LANGUAGES[target], "provider": "MyMemory",
                })

        return jsonify({
            "success": False,
            "error": (
                "All providers failed. "
                + " ".join(f"{k}: {v}" for k, v in errors.items() if v)
                + " To get correct translations reliably, add a free "
                "DeepL Developer key in a .env file as DEEPL_API_KEY."
            ),
        }), 502
    except Exception:
        app.logger.exception("Unexpected translation error")
        return jsonify({"success": False, "error": "Something went wrong. Please try again."}), 500


if __name__ == "__main__":
    # Local run: python app.py  -> http://127.0.0.1:5000/
    # Public hosting (Render) does NOT use this block: it runs
    # `gunicorn app:app` (see Procfile / render.yaml), which reads
    # the PORT environment variable itself. This block only makes
    # the local run respect PORT too, and turns debug off unless
    # you explicitly set FLASK_DEBUG=1.
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
