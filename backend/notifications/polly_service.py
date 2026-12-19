"""Amazon Polly synthesis. Punjabi is explicitly unavailable in Polly today."""
import base64
import os

VOICE_OPTIONS = {
    "en": {"voice": "Aditi", "language_code": "en-IN"},
    "hi": {"voice": "Aditi", "language_code": "hi-IN"},
}


def synthesize_advisory(text, language, client=None):
    """Return real MP3 data only after Polly returns an AudioStream."""
    if language not in VOICE_OPTIONS:
        return {"status": "unsupported_language", "language": language, "voice": None,
                "mime_type": None, "audio_base64": None,
                "detail": "Amazon Polly has no Punjabi (pa-IN) voice; no audio was generated."}
    selection = VOICE_OPTIONS[language]
    if os.getenv("FROSTGUARD_AWS_MODE", "local").lower() != "aws":
        return {"status": "local_mode", "language": language, "voice": selection["voice"],
                "mime_type": None, "audio_base64": None,
                "detail": "Local demo mode does not call Amazon Polly and does not generate fake audio."}
    try:
        if client is None:
            import boto3
            client = boto3.client("polly", region_name=os.getenv("AWS_REGION"))
        response = client.synthesize_speech(Text=text, OutputFormat="mp3", VoiceId=selection["voice"],
                                            LanguageCode=selection["language_code"], Engine="standard")
        stream = response.get("AudioStream")
        audio = stream.read() if stream else b""
        if not audio:
            return {"status": "failed", "language": language, "voice": selection["voice"], "mime_type": None,
                    "audio_base64": None, "detail": "Polly returned no audio stream."}
        return {"status": "generated", "language": language, "voice": selection["voice"], "mime_type": "audio/mpeg",
                "audio_base64": base64.b64encode(audio).decode("ascii"), "detail": None}
    except Exception as exc:
        return {"status": "failed", "language": language, "voice": selection["voice"], "mime_type": None,
                "audio_base64": None, "detail": f"Polly synthesis failed: {exc.__class__.__name__}"}
