# Request or make a change

## The easy way

[Fill in a form](https://github.com/ClockworkBlack/Model_Tracker/issues/new/choose). Check the [open requests](https://github.com/ClockworkBlack/Model_Tracker/issues) first, and add a comment if yours is already there.

What makes a request easy to accept:

- **A link to the source.** A test's own leaderboard or the maker's model page is best.
- **The exact model name**, including its version and size.
- **The date you read the figure**, because leaderboards change.
- **One model or correction per request.**

## Editing the data yourself

1. Fork the repository.
2. Open `AI_Model_Tracker.xlsx`. The data tabs are hidden: right-click any tab and choose Unhide.
3. Add your row to the first blank row of the right tab:
   - **All Models data** for language model scores
   - **Specialist data** for image, video, speech, coding and embedding models
   - **Models** and **Hardware** for a new open language model, so its memory needs are known
   - **Parts** for a new GPU, chip or RAM type, then **Rigs** for the computer
   - **Sources** for where the figure came from
4. Leave the calculated columns alone. The Rank, Order and key columns fill themselves in where formulas are ready.
5. Put your own parts back to the example on My Rig if you changed them, so your settings aren't shared.
6. Save the workbook, then update the plain files:

   ```
   pip install openpyxl
   python scripts/export_csv.py
   ```

7. Open a pull request and link your source.

Don't edit the files in `data/` by hand. They are rebuilt from the workbook, so your change would be lost.

Two people can't edit the workbook at the same time without a conflict. For more than a few rows, open a request first.
