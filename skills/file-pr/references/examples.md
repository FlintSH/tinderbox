# Illustrative examples

The files, links and results below are fictional. Replace them with actual evidence.

### Interface

````markdown
| Review | Summary |
| --- | --- |
| **What** | **Retry** resumes an interrupted upload where it stopped. |
| **Why** | A brief Wi-Fi drop could force you to send a large file twice. |
| **How** | The app checks which parts arrived and sends only the missing ones. |

## Demo

Same video, same disconnect at **68%**.

| Before | After |
| :---: | :---: |
| ![Retry restarted at zero](https://example.org/before.png) | ![Retry resumed at 68%](https://example.org/after.png) |

[Watch the phone demo](https://example.org/phone.mp4)

## Verification

- [x] **Desktop** · Retry resumed at 68%.
- [x] **Phone** · Reconnecting preserved progress.
- [x] **File check** · The downloaded video matched the original.

<details>
<summary>How to verify this yourself</summary>

1. Disconnect during an upload.
2. Reconnect and select **Retry**.
3. Compare progress with the last completed part.

</details>

> [!NOTE]
> Closing the tab still ends the upload.
````

### Backend

````markdown
| Review | Summary |
| --- | --- |
| **What** | Expired share links now block direct downloads too. |
| **Why** | A saved download URL could outlive the share link. |
| **How** | The server checks expiry when each download starts. |

## Demo

The same saved URL one minute after expiry returned `410 Gone` instead of `200 OK`.

## Verification

- [x] **Expired link** · No file data was sent.
- [x] **Active link** · The original file downloaded normally.
- [ ] **Clock skew** · Skipped because the test clock was unavailable.
````

### Documentation

````markdown
| Review | Summary |
| --- | --- |
| **What** | The setup guide now covers sharing your first file. |
| **Why** | The guide ended at sign-in. |
| **How** | Three steps walk new users through the upload controls. |

## Demo

> Select **Upload**, choose a file, then select **Copy link**. Open the link in a new tab.

## Verification

- [x] **Fresh account** · The steps produced a working link.
- [x] **Docs build** · The guide built without broken links.
````
