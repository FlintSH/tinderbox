# The slow row, 9.6 seconds, 576 frames

Idea: we dive into one row of a real page and watch its time change. The page is a real picture, `page.png`, 2880 x 1800 px, and has to stay sharp. One colour is new (amber). No voice.

| Scene | Frames | What is seen |
| --- | --- | --- |
| page | 0 to 95 | Frame 0 shows the whole picture `page.png`, as large as it fits, on near black. A mouse pointer comes in from the lower right and stops dead on the row "Export" on frame 48. That row lies at x 640, y 860, 2080 x 120 in the pixels of the picture. A white selection snaps around the row on frame 48. |
| dive | 96 to 287 | The camera flies into the row, speeds up and stops dead on frame 72 with the row 1700 px wide in the middle of the page. The selection stays around the row all the way. On frame 96 the label "4.2 s" lands below the row, large and grey-blue. On frame 144 it is replaced at once by "0.3 s" in amber, and the selection turns amber with it. Both values come from `export` in numbers.json. |
| result | 288 to 479 | A hard cut to an empty page. On frame 0 the headline of `export` ("−93%") lands, more than 300 px high. On frame 48 "Export, median of 9" appears under it, on frame 72 the note "invented for a test". It holds. |
| end | 480 to 575 | The name "Ledger" lands large in the middle on frame 0. Then nothing moves. |
