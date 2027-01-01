undefined

### SpriteService low-memory generation fencing

- The general SpriteService cache had a race not covered by the original memory-trim work: an in-flight sprite/ball/version/Showdown/BDSP decode could finish after Android reported memory pressure and insert its bitmap into the just-cleared cache. The cache now advances a generation on trim, and every asynchronous insertion checks that generation. Pre-trim results are disposed instead of retained. The separate Showdown icon-sheet cache is generation-fenced too, including waiter handling, so a pre-trim sheet cannot reappear after the trim callback.


### Compiler follow-up (run 53217068302)

- The first complete Android compile reached the app and reported seven errors: two missing imports for AppAssetImageCache, a stale boolean assignment to the now-atomic Home update flag, a missing Editor Lab touch redraw callback, one nullable Pokepark waiter-list result, and two obsolete picker launch fields. Each corresponding source site is corrected in the follow-up commit; the next current-head build must verify the fixes rather than relying on this diagnosis.


### Pokepark stale-load native memory release

- Generation-fenced Pokepark portrait/sheet loads previously prevented stale results from entering the cache but left rejected native bitmaps for finalization. The loaders now dispose only results that were never published to the cache, while continuing to drop cached references without disposing frames a painter may still hold.


### Additional Bank art cache ownership

- Bank wallpaper images and ChipItems item images were retained in static dictionaries without joining the global low-memory trim path. Both caches are now generation-fenced: trim clears cached references and wakes pending views; results from pre-trim workers are rejected and disposed rather than repopulating the caches.
- ChipItems also now disposes its temporary decoded/reduced SKBitmap immediately after creating the cached SKImage. Results rejected because of trim dispose the never-published SKImage.
- BoxOverview's per-cell Showdown icon subsets are keyed by the backing sheet SKBitmap, keeping the entire sheet reachable even after SpriteService clears its own reference. The subset map now clears on memory trim, releasing those sheet references.
