from .models import ADMINISTRATOR_CAPABILITIES, AdministratorProfile, Role


def administrator_permissions(user):
    if not user.is_authenticated or not user.grants.filter(role=Role.ADMIN).exists():
        return set()
    profile = AdministratorProfile.objects.filter(user=user).only("permissions").first()
    # Existing administrators keep full access until an authorised administrator
    # deliberately assigns a more limited profile.
    if profile is None:
        return set(ADMINISTRATOR_CAPABILITIES)
    return set(profile.permissions) & set(ADMINISTRATOR_CAPABILITIES)


def has_administrator_permission(user, capability):
    return capability in administrator_permissions(user)
