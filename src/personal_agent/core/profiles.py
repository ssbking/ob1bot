SAMPLE_PROFILES = ("personal", "work-tiaash", "projects")


def is_valid_profile(profile: str) -> bool:
    return profile in SAMPLE_PROFILES
