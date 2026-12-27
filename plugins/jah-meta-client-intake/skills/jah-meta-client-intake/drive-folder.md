# Shared Drive folder for a client's logos, photos and videos

Goal: one folder with 4 subfolders, shared with the named people only. Never use "Anyone with the link": a client's photos and videos are private.

## By hand (about 5 minutes)

1. Go to [drive.google.com](https://drive.google.com). Click **New**, then **Folder**. Name it `<Client name> - ads`. Click **Create**. [1]
2. Open the folder. Click **New**, then **Folder** four times. Name them: `1 Logos`, `2 Photos`, `3 Videos`, `4 Other` (brand guide, past ads, anything else). [1]
3. Go back up, select the main folder and click **Share**. [2]
4. Type the email address of each person who should have access: the client contact and you. Pick the role **Editor** for the client (so they can add files) and **Editor** for you. Leave the notification box ticked. Click **Send**. [2]
5. Open **Share** again. Under **General access**, check that it says **Restricted** ("Only people who have been given access can open the file"). If it says anything else, change it to Restricted and click **Done**. [2]
6. Click **Copy link** and put that link in `advertiser.json` as `drive_folder` (an old folder may still use `client.json`, which works too).

How to check: open the link in a private browser window where you are not signed in. You should be asked to sign in or request access. If the folder opens, it is public. Fix step 5.

## With the Google Drive connector in Claude (if you have it)

Paste this, with your own names and emails:

```
Using the Google Drive connector, make a folder named "<Client name> - ads" with 4 subfolders named "1 Logos", "2 Photos", "3 Videos" and "4 Other". Share the main folder only with these people as Editor: <client email>, <my email>. Do not make any link public. Then show me the folder link and who it is shared with.
```

Then do the private-window check above. This route has not been tested for this course. The connector may refuse some changes to folders it did not create.

## Sources

1. [Create a folder in Google Drive](https://support.google.com/drive/answer/2375091)
2. [Share files from Google Drive](https://support.google.com/drive/answer/2494822)
