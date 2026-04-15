from django.apps import AppConfig


class UsersConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'users'
    
    def ready(self):
        # Compatibility patch: ensure RequestContext.__copy__ works when copying contexts
        # (fixes TypeError: RequestContext.__init__() missing 1 required positional argument: 'request')
        try:
            from copy import copy as _copy
            from django.template import context as _context_module

            def _requestcontext_copy(self):
                """Create a shallow copy of RequestContext without calling __init__.

                Some Django versions have context implementations where invoking
                __init__ or using copy.copy on nested render_context leads to
                AttributeError due to changed internals. Constructing a new
                instance via object.__new__ and shallow-copying known attributes
                is safer and sufficient for template rendering.
                """
                cls = self.__class__
                # Create instance without running __init__ to avoid signature/runtime mismatches
                duplicate = object.__new__(cls)

                # Copy obvious attributes (shallow copies where appropriate)
                if hasattr(self, 'request'):
                    duplicate.request = self.request
                if hasattr(self, 'dicts'):
                    try:
                        duplicate.dicts = self.dicts[:]
                    except Exception:
                        duplicate.dicts = list(self.dicts)
                else:
                    # ensure attribute exists for downstream code
                    duplicate.dicts = []

                # render_context can be complex; avoid deep copying internals that rely on
                # super() implementations. Use the same reference to be safe.
                if hasattr(self, 'render_context'):
                    duplicate.render_context = getattr(self, 'render_context')
                else:
                    duplicate.render_context = None

                duplicate.template = getattr(self, 'template', None)
                duplicate._processors = getattr(self, '_processors', None)
                duplicate._processors_index = getattr(self, '_processors_index', len(duplicate.dicts))
                duplicate.use_l10n = getattr(self, 'use_l10n', None)
                duplicate.use_tz = getattr(self, 'use_tz', None)
                duplicate.autoescape = getattr(self, 'autoescape', True)

                return duplicate

            # Always apply the RequestContext.__copy__ patch to ensure copy() works
            _context_module.RequestContext.__copy__ = _requestcontext_copy
        except Exception:
            # If the environment doesn't match expectations, fail silently — admin will raise the original error which is more informative
            pass

        import users.signals

