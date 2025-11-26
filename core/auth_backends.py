import logging
import ssl
from typing import Any, Dict, Optional, Tuple

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import BaseBackend

from ldap3 import BASE, SUBTREE, Connection, Server, Tls
from ldap3.core.exceptions import LDAPBindError, LDAPException

logger = logging.getLogger(__name__)
UserModel = get_user_model()


class LDAPBackend(BaseBackend):
    """
    Authenticate users against an LDAP directory using ldap3.
    """

    def authenticate(self, request, username: Optional[str] = None, password: Optional[str] = None, **kwargs):
        if not self._ldap_enabled():
            return None

        if not username or not password:
            return None

        try:
            user_dn, attributes = self._bind_and_get_user(username, password)
        except LDAPBindError:
            logger.info("LDAP bind failed for user '%s'", username)
            return None
        except LDAPException as exc:
            logger.error("Unexpected LDAP error for user '%s': %s", username, exc, exc_info=True)
            return None

        if not user_dn:
            return None

        return self._get_or_create_user(username, attributes)

    def _ldap_enabled(self) -> bool:
        return bool(getattr(settings, "LDAP_ENABLED", False) and getattr(settings, "LDAP_SERVER_URI", ""))

    def _server(self) -> Server:
        tls_config = None
        if settings.LDAP_USE_SSL:
            validate = ssl.CERT_NONE if getattr(settings, "LDAP_TLS_SKIP_VALIDATE", True) else ssl.CERT_REQUIRED
            tls_config = Tls(validate=validate)
        return Server(settings.LDAP_SERVER_URI, use_ssl=settings.LDAP_USE_SSL, tls=tls_config)

    def _bind_and_get_user(self, username: str, password: str) -> Tuple[Optional[str], Optional[Dict[str, str]]]:
        server = self._server()
        user_dn_template = getattr(settings, "LDAP_USER_DN_TEMPLATE", "")
        if user_dn_template:
            user_dn = user_dn_template.format(username=username)
            conn = Connection(server, user=user_dn, password=password, auto_bind=True)
            attributes = self._extract_attributes(conn, user_dn)
            conn.unbind()
            return user_dn, attributes

        bind_dn = getattr(settings, "LDAP_BIND_DN", "")
        bind_password = getattr(settings, "LDAP_BIND_PASSWORD", "")
        if not bind_dn or not bind_password:
            raise LDAPException("LDAP bind DN/password required when no USER_DN_TEMPLATE is provided")

        conn = Connection(server, user=bind_dn, password=bind_password, auto_bind=True)
        search_filter = getattr(settings, "LDAP_SEARCH_FILTER", "(sAMAccountName={username})").format(username=username)
        search_base = getattr(settings, "LDAP_SEARCH_BASE", "")
        if not search_base:
            raise LDAPException("LDAP_SEARCH_BASE must be configured for service account searches")

        ldap_attrs = list(settings.LDAP_ATTR_MAP.values())
        conn.search(search_base, search_filter, attributes=ldap_attrs or None, search_scope=SUBTREE)
        if not conn.entries:
            conn.unbind()
            return None, None

        entry = conn.entries[0]
        user_dn = entry.entry_dn
        conn.rebind(user=user_dn, password=password)
        attributes = self._to_local_attributes(entry)
        conn.unbind()
        return user_dn, attributes

    def _extract_attributes(self, conn: Connection, user_dn: str) -> Dict[str, Any]:
        ldap_attrs = list(settings.LDAP_ATTR_MAP.values())
        if not ldap_attrs:
            return {}
        conn.search(user_dn, "(objectClass=*)", attributes=ldap_attrs, search_scope=BASE)
        if not conn.entries:
            return {}
        entry = conn.entries[0]
        return self._to_local_attributes(entry)

    def _to_local_attributes(self, entry) -> Dict[str, Any]:
        entry_dict = entry.entry_attributes_as_dict
        mapped = {}
        for local_attr, ldap_attr in settings.LDAP_ATTR_MAP.items():
            if ldap_attr not in entry_dict:
                continue
            value = entry_dict.get(ldap_attr)
            if isinstance(value, (list, tuple)):
                value = value[0] if value else None
            mapped[local_attr] = value
        return mapped

    def _get_or_create_user(self, username: str, attributes: Optional[dict]):
        defaults = {}
        if attributes:
            if email := attributes.get("email"):
                defaults["email"] = email
            if first_name := attributes.get("first_name"):
                defaults["first_name"] = first_name
            if last_name := attributes.get("last_name"):
                defaults["last_name"] = last_name
        user, _ = UserModel.objects.get_or_create(username=username, defaults=defaults)
        update_fields = []
        for field in ("email", "first_name", "last_name"):
            value = defaults.get(field)
            if value and getattr(user, field) != value:
                setattr(user, field, value)
                update_fields.append(field)
        if update_fields:
            user.save(update_fields=update_fields)
        return user

