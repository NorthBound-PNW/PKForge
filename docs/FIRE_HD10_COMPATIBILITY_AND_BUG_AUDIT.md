undefined

### SpriteService low-memory generation fencing

- The general SpriteService cache had a race not covered by the original memory-trim work: an in-flight sprite/ball/version/Showdown/BDSP decode could finish after Android reported memory pressure and insert its bitmap into the just-cleared cache. The cache now advances a generation on trim, and every asynchronous insertion checks that generation. Pre-trim results are disposed instead of retained. The separate Showdown icon-sheet cache is generation-fenced too, including waiter handling, so a pre-trim sheet cannot reappear after the trim callback.


### Compiler follow-up (run 53217068302)

- The first complete Android compile reached the app and reported seven errors: two missing imports for AppAssetImageCache, a stale boolean assignment to the now-atomic Home update flag, a missing Editor Lab touch redraw callback, one nullable Pokepark waiter-list result, and two obsolete picker launch fields. Each corresponding source site is corrected in the follow-up commit; the next current-head build must verify the fixes rather than relying on this diagnosis.


### Pokepark stale-load native memory release

- Generation-fenced Pokepark portrait/sheet loads previously prevented stale results from entering the cache but left rejected native bitmaps for finalization. The loaders now dispose only results that were never published to the cache, while continuing to drop cached references without disposing frames a painter may still hold.
