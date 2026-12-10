# Next available rack (Squarespace widget)

Shows "Next available Small Rack / Full Rack: start – end" on
forty-elephants.com/small-rack-services and /full-rack-services.

How it works:

1. `build.py` asks Booqable's API (`inventory_levels`) how many racks of each
   type are free for a full 3-week booking (10 AM drop-off on day 1 to 6 PM
   pickup on day 21), starting tomorrow, skipping start dates whose drop-off or pickup falls
   outside Booqable's opening hours or inside a Booqable closure.
   The first date with a free rack wins. It writes `availability.json`.
2. `.github/workflows/update.yml` runs that every hour on GitHub Actions and
   commits `availability.json` when it changes.
3. `embed.html` goes in a Squarespace Code block. It loads the JSON and shows
   the dates. If the data can't load, it stays hidden.

These files are meant for a **separate public repo** (`stlaudiopost/rack-availability`),
because the main Forty Elephants repo is private and its files can't be read
by website visitors. The JSON holds only two date ranges; no customer data.

## One-time setup

1. On GitHub, create a new **public** repo `stlaudiopost/rack-availability`
   (empty, no README).
2. In that repo: Settings → Secrets and variables → Actions → New repository
   secret. Name `BOOQABLE_API_TOKEN`, value: the Booqable API token.
3. Copy the files in this folder into it (Claude can push them once the repo
   exists and is added to the session), then Actions → "Update rack
   availability" → Run workflow once.
4. In Squarespace, edit the Small Rack page: add a Code block where the
   message should go, paste `embed.html`, keep `data-rack="small"`. Do the
   same on the Full Rack page with `data-rack="full"`.

## Notes

- Uses Booqable's rack *count*, like Booqable's own booking calendar. A date
  can show as open even if no single rack number is free all three weeks;
  staff then shuffle rack assignments.
- Store hours and closures come from Booqable's operating rules (Settings →
  opening hours / "away" periods). A date is skipped if the drop-off or the
  pickup falls while the store is closed. Add future closures in Booqable and
  the widget picks them up within the hour.
- Product IDs: Small Rack `f108340c-…`, Full Rack `9c733951-…` (in `build.py`).
