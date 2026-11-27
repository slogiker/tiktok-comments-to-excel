# TikTok Comments to Excel

Turn comments from **one public TikTok video** into a filterable `.xlsx` file. Pick what to include in a browser form; you don't need to edit code. The app runs on your computer, not on GitHub.

## Get started

1. On GitHub, click **Code → Download ZIP**, then **extract** the ZIP. Don't run files directly from inside the ZIP.
2. Install [Python 3.10 or newer](https://www.python.org/downloads/) if you don't have it. On Windows, enable **Add Python to PATH** if the installer offers it.
3. Start the app:
   - **Windows:** double-click `Start-Windows.bat` in the extracted folder.
   - **Mac / Linux:** open Terminal, type `sh` followed by a space, drag `start.sh` from the extracted folder into Terminal, and press Enter. On Linux you can also open a terminal in the folder and run `sh start.sh`. If Linux says `venv` is unavailable, install your distribution's Python venv package and retry.
4. The first launch downloads two Python libraries and their dependencies. The browser should open automatically. If not, copy the `http://127.0.0.1:…` address from the startup window into your browser. Keep the window open while using the app.
5. Click **Download demo Excel** to try it with fictional comments. No Apify account or live request is needed for the demo.

## Export real comments

1. Open a public TikTok video and copy its full address (for example, `https://www.tiktok.com/@creator/video/1234567890123456789`). If you have a short share link, open it first and copy the resulting full address.
2. Switch to **Use a TikTok video**, paste the link, and paste your own token from [Apify → Settings → API & Integrations](https://console.apify.com/settings/integrations). Live exports use your Apify credits; the [scraper's pricing page](https://apify.com/epctex/tiktok-comment-scraper/pricing) lists a Free plan with included credits. The app requests a **US$0.25 cap per run** from Apify; replies can cost extra within the cap.
3. Pick up to **500 rows** and tick the columns you want: comment text, username, likes, posted date (UTC), reply count, language, IDs or the video link. Usernames are off by default. Enable **Include replies** to fetch reply text; the **Reply count** column is just a number and does not fetch replies by itself.
4. Choose **Comments only** or **Comments + summary sheet**. Optionally sort the downloaded rows by likes. This sorts only the rows returned, not all comments on TikTok.
5. Confirm the run charges and click **Export to Excel**. Check your browser's Downloads. A video may return fewer rows than requested; an empty result still produces a workbook with headers.

Close the startup window (or press `Ctrl+C` in it) when you're finished. If the browser disconnects during a live export, check **Runs** in Apify before retrying; closing your local app doesn't necessarily cancel a cloud run.

## Where the data goes

The form runs on your computer. In live mode the app sends your token and video URL to Apify, where the Actor runs and saves results in its dataset. Choosing fewer columns limits the Excel file, not what the Actor collects. The app doesn't save your token, store the spreadsheet itself, or upload it anywhere; your browser downloads it. Keep tokens private and use exported data responsibly. Don't deploy this local app as a public web service.

## For contributors

With dependencies installed, run `python -m unittest discover -s tests -v`. Tests use fictional data and mocked Apify responses; they do not start billable runs. The integration follows the [Actor input schema](https://apify.com/epctex/tiktok-comment-scraper/input-schema) and [Apify run API](https://docs.apify.com/api/v2/actors-runs-post).
