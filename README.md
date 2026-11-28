# TikTok Comments to Excel

Turn comments from **one public TikTok video** into a filterable `.xlsx` file. Pick what to include in a browser form; you don't need to edit code. The app runs on your computer, not on GitHub.

## Get started

1. On GitHub, click **Code → Download ZIP**, then **extract** the ZIP. Don't run files directly from inside the ZIP.
2. Install [Python 3.10 or newer](https://www.python.org/downloads/) if you don't have it. On Windows, enable **Add Python to PATH** if the installer offers it. Live exports also use `curl`; if the app says it is missing, install [curl](https://curl.se/download.html) or use your system package manager.
3. Start the app:
   - **Windows:** double-click `Start-Windows.bat` in the extracted folder.
   - **Mac / Linux:** open Terminal, type `sh` followed by a space, drag `start.sh` from the extracted folder into Terminal, and press Enter. On Linux you can also open a terminal in the folder and run `sh start.sh`. If Linux says `venv` is unavailable, install your distribution's Python venv package and retry.
4. The first launch downloads two Python libraries and their dependencies. The browser should open automatically. If not, copy the `http://127.0.0.1:…` address from the startup window into your browser. Keep the window open while using the app.
5. To try it with fictional comments, select **Try with sample data** and click **Download demo Excel**. This does not contact any service.

## Export real comments

1. Open a public TikTok video and copy its full address (for example, `https://www.tiktok.com/@creator/video/1234567890123456789`). If you have a short share link, open it first and copy the resulting full address.
2. Switch to **Use a TikTok video** and paste the link. No account, trial, or API key is needed.
3. Pick up to **500 rows** and tick the columns you want: comment text, username, likes, posted date (UTC), reply count, comment ID or the video link. Usernames are off by default. This version exports top-level comments, not reply text.
4. Choose **Comments only** or **Comments + summary sheet**. Optionally sort the downloaded rows by likes. This sorts only the rows returned, not all comments on TikTok.
5. Click **Export to Excel**. Check your browser's Downloads. A video may return fewer rows than requested; if no comments are returned, the workbook still has column headers.

Close the startup window (or press `Ctrl+C` in it) when you're finished.

## Where the data goes

The form runs on your computer. In live mode it sends the public video URL to [TikWM](https://www.tikwm.com/), a third-party service. Choosing fewer columns limits the Excel file, not the service's response. The app doesn't upload or store the spreadsheet; your browser downloads it. TikWM can change its endpoint or rate limits, so live exports may stop working. Don't deploy this local app as a public web service.

## For contributors

With dependencies installed, run `python -m unittest discover -s tests -v`. The automated suite uses fictional data and mocked TikWM responses, without external calls.
