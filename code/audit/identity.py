from collections import defaultdict
from .models import tokens, timestamp


class IdentityIndex:
    def __init__(self, identities, history):
        self.identities = {r["user_id"]: r for r in identities}
        self.history = defaultdict(list)
        self.email_candidates = defaultdict(set)
        self._alias_cache = {}
        for row in identities:
            self.email_candidates[row["email"].lower()].add(row["user_id"])
        for row in history:
            self.history[row["user_id"]].append(row)
            for field in ("old_value", "new_value"):
                for token in tokens(row[field]):
                    if token.startswith("email:"):
                        self.email_candidates[token[6:]].add(row["user_id"])

    def aliases(self, user_id, cutoff, mode="strict"):
        cache_key = user_id, cutoff, mode
        if cache_key in self._alias_cache:
            return self._alias_cache[cache_key]
        row = self.identities[user_id]
        result = tokens(user_id)
        if mode == "relaxed" or timestamp(row["updated_at"]) <= timestamp(cutoff):
            for field in ("email", "phone", "email_hash"):
                result |= tokens(row[field])
        for event in self.history[user_id]:
            # An old value existed before its change; new values need the event.
            result |= tokens(event["old_value"])
            if mode == "relaxed" or timestamp(event["event_time"]) <= timestamp(cutoff):
                result |= tokens(event["new_value"])
        self._alias_cache[cache_key] = result
        return result

    def resolve(self, email, cutoff, mode="strict"):
        needle = "email:" + email.lower()
        matches = [uid for uid in self.email_candidates.get(email.lower(), set()) if needle in self.aliases(uid, cutoff, mode)]
        if len(matches) != 1:
            return None, set(), ["identity_unresolved" if not matches else "identity_ambiguous"]
        uid = matches[0]
        return uid, self.aliases(uid, cutoff, mode), []

    def owners(self, values):
        return {uid for uid in self.identities if self.aliases(uid, "9999-01-01T00:00:00Z", "relaxed") & values}
