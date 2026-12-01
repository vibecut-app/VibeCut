**Title:** VibeCut: Progress review

**Team:** Barbie Zhu, Xin Yu (Sarah) Ai · deck attached (5 slides)

**1. Problem and user.** A vlogger films 100 clips of their day. Then editing takes hours in CapCut, so the day sits on their phone and most days never get posted. That's who we're building for: day-in-my-life and travel vloggers.

**2. Product.** So VibeCut edits the day for you. Drop in the clips, pick vertical or wide and a look, and it picks the best moments, cuts them to music and adds captions. Change anything, then share. Only your own footage, nothing AI-made, and it runs on your Mac.

**3. Evidence.** Our first user wouldn't post it. Then she would.
- Early Oct: Sarah would post 0 of 3 videos.
- Oct 11: 1 of 2. "I'd post the first 40 seconds. The ending drags."
- Oct 19: "The cut is too random."
- Oct 24: our taste score went from −10.5 to +1.3, the same range as good vlogs.
- Behind it: 20/20 test cases pass, and our taste model tells real vlogs from broken ones 92% of the time.

**4. What we heard → what we did.** Every note changed the product.
- "The ending drags" (Sarah): now it ends on the best shot.
- "The cut is too random" (Sarah): now it cuts scene by scene, wide to close, like real vlogs.
- Our guests said taste can be measured, for example by views and likes. So we ranked vlogs by likes per view (against each creator's usual video) and trained our taste model on the top ones.
- Our AI test users (5 simulated personas, not real people) had one more note: one user isn't enough.

**5. Biggest risk and next experiment.** Will 20 strangers post it?

**Risk:** fixing mistakes might not be enough. People post because of the story, and YouTube and CapCut already make free drafts.

**Next: free edits by DM.**
- Where: TikTok and Instagram DMs to day-in-my-life vloggers with 5–50k followers, and our campus creator groups.
- Mon Oct 26 – Tue Oct 27: DM 20 vloggers. They send a day of clips, nothing to install, and we send the video back within a day.
- Goal: 8 send clips by Fri Oct 30, 4 post it within 48 hours (by Mon Nov 2), 2 send another day by Sun Nov 8.
- Fewer than 3 posts? Back to the edit.
