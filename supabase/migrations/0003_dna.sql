-- VibeCut: your style (web/backend/dna.py) -- the creator's answer to each
-- trait VibeCut knows (yes / no, a little less or more, this video or
-- always) under key "decisions", and each named style under "style:<id>".
-- Same table, one more kind; a deleted style is a row whose value is
-- {"deleted": true}, so every computer drops it.

alter table preferences drop constraint if exists preferences_kind_check;
alter table preferences add constraint preferences_kind_check
  check (kind in ('default', 'rule', 'profile', 'vibe', 'resource', 'dna'));
