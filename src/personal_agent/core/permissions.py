from .profiles import is_valid_profile


def validate_profile_scope(active_profile: str, all_profiles: bool = False) -> str:
    if all_profiles:
        return "shared"
    if not is_valid_profile(active_profile):
        raise ValueError(f"Unknown profile: {active_profile}")
    return active_profile
