/* Copy this word for word into a tracker's main script, after the code that recomputes awards and publishes. Then call
   SaveSync.start({...}) once, after the page has loaded its progress and published for the first time.

   kept      an object inside the tracker's own saved progress, {} at first, so that it is saved, exported and imported with it
   level(id) how far something is now: 0 for not done, 1 for done, or the medal's number. undefined for an ID this tracker doesn't know
   set(id, value, at)  mark it as done, or raise it to that medal. at is when, or null when nobody knows. Don't save or draw yet
   finish(ids, quiet)  once after everything is set, and also when nothing was: save, recompute, publish and draw. No pop-ups when quiet

   When somebody unticks or lowers something by hand, call SaveSync.off(id, level it had). When they tick it again, SaveSync.on(id).
   After an import, or after everything is cleared, call SaveSync.again(kept) with the new object. */
const SaveSync = {
  play: window.MediaDashboardPlay || null, kept: {}, to: null,
  start(to) {
    this.to = to; this.kept = to.kept || {}; if (!this.play) return;   // opened on its own, or in a dashboard that can't do this
    window.addEventListener('media-dashboard-play', e => this.follow(e.detail.first === true));
    if (this.play.read) this.follow(this.play.first === true);
  },
  follow(first) {
    const {play, kept, to} = this; if (!play || !play.read) return;
    const quiet = first || !kept.read, ids = [], off = kept.off || (kept.off = {});
    for (const [id, value] of Object.entries(play.items)) {
      const now = to.level(id); if (now === undefined || !(value > now)) continue;             // only ever add or raise
      if (Object.prototype.hasOwnProperty.call(off, id) && value <= off[id]) continue;         // unticked by hand: it stays unticked
      delete off[id]; to.set(id, value, play.dates && play.dates[id] || (quiet ? null : new Date().toISOString())); ids.push(id);
    }
    kept.read = play.read; to.finish(ids, quiet);
  },
  off(id, was) {
    if (!this.play || !this.kept.read) return; const v = this.play.items[id];
    if (v || !this.play.read) (this.kept.off || (this.kept.off = {}))[id] = v || was || 1;     // until the save has something better
  },
  on(id) { if (this.kept.off) delete this.kept.off[id]; },
  again(kept) { this.kept = kept || {}; this.follow(true); },
};
