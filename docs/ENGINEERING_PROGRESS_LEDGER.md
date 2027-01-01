undefined

## 2027-01-01 follow-up: SpriteService late-load race

- Fixed a memory-pressure race in SpriteService: its low-memory callback previously cleared cache dictionaries but did not invalidate in-flight asynchronous workers. Added a cache-generation fence shared by ordinary sprites, balls, version sprites, Showdown fronts, shiny sprites and BDSP icons, plus a separate generation for the global Showdown icon sheet. Results from before a trim are discarded and disposed instead of inserted after memory trim. The icon-sheet waiter queue is released on trim so visible surfaces can ask again.
- Moved final source-guard failure/success reporting to the actual end of the Python script. Previously AutopilotArt and SaveDial checks were placed after an early final block and could report success before those checks ran.
