---
name: amazon-listing-media-updater
description: >-
  Update Amazon listing images (main/hero image, gallery, swatch) and A+ Content
  safely across several marketplaces and languages, for example one German, one
  English and one French image set for the same product in the EU. Reads what each
  store shows now, uploads full-size files (no small inline limit) or imports them
  from your own HTTPS content server, changes only the slots you name, previews
  every change with a dryRun and an Amazon validation preview, applies it only on
  your OK, then checks each store separately. Use for "update my hero image",
  "replace listing images", "localized images per marketplace", "German images on
  amazon.de", "update A+ content", "A+ per language", "images from our content
  server", or "upload large images".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Listing Images & A+ Updater
  access: write
  category: Listings & Content
  interface: both
  output: action
---

# Listing Images & A+ Updater

Updates the main (hero) image, gallery images, swatch and A+ Content of existing
Amazon listings, one marketplace and one language at a time, without losing the
images and modules you did not mean to touch. Every change is previewed first and
reaches Amazon only after the user approves it. Works in any MCP client; image
imports from a URL also need the DataDoe REST API.

## When to use this

- Refresh the hero image or gallery of a product family in several stores.
- Keep language-specific images apart, for example German images on amazon.de and
  English images on amazon.co.uk.
- Create or change A+ Content per store and language.
- Images are larger than an AI chat can attach, or they already live on your own
  content server or CDN.
- Trigger phrases: "update my hero image", "replace listing images", "localized
  images per marketplace", "update A+ content", "images from our content server".

## Ground rules (read before every run)

1. **One marketplace = one Seller account in DataDoe = one Action.** Each Amazon store
   is a separate Seller or Vendor in DataDoe (`sellers_and_vendors_list`). An Action
   changes only the store of the `sellerOrVendorId` you pass. Files are tied to one
   Seller or Vendor too, so upload or import every file for the store that will use
   it, even when the same picture goes to several stores.
2. **Send only the slots you change.** In `AMAZON_LISTINGS_UPDATE`, a file UUID
   replaces that slot, an omitted slot stays unchanged and `null` removes the slot
   (Seller Central only). Never send `null` unless the user asked to remove that
   image. Never "clear" a gallery to rebuild it.
3. **A+ updates replace the whole document.** `AMAZON_APLUS_CONTENT_UPDATE` takes the
   complete document. Start from the current `AMAZON_APLUS_CONTENT_FIND` output and
   keep every module you are not changing, or the missing modules disappear.
   **The ASIN links are replaced as a whole list too.** Amazon replaces all ASINs of a
   document with the list in `AMAZON_APLUS_CONTENT_ASINS_UPDATE`, and an ASIN that is
   left out loses the content. Read the current list with
   `AMAZON_APLUS_CONTENT_ASINS_FIND` and send every ASIN that stays plus the new
   ones, never the new ones alone.
   **Stop when the list is not complete or does not fit.** `AMAZON_APLUS_CONTENT_ASINS_FIND`
   returns one page. A `nextPageToken` in its result means more ASINs are linked than
   it shows, and the rest cannot be read: do not run the update, tell the user. One
   document takes at most 100 ASINs in `AMAZON_APLUS_CONTENT_ASINS_UPDATE`: when the
   list with the new ASINs is longer, do not run it either. Never split the list of one
   document over several items or requests: each request replaces the one before.
   **A change sends an approved document back to draft.** After
   `AMAZON_APLUS_CONTENT_UPDATE` or `AMAZON_APLUS_CONTENT_ASINS_UPDATE` Amazon sets an
   approved document to `DRAFT`, without a warning. Submit it again with
   `AMAZON_APLUS_CONTENT_PUBLISH`, as the last step: until Amazon approves it, the
   stores keep the version approved before and the new ASINs show nothing. In one
   store and language an ASIN shows one A+ document and one Brand Story at a time, so
   a document approved for an ASIN that already shows another one of the same kind
   there takes its place.
4. **Amazon decides what each store shows.** DataDoe submits images for the selected
   store only. Amazon can still show the same image in several European stores, and
   it may keep an existing image. Verify each store after processing (step 9). If a
   store keeps showing another store's image, report it; Amazon Seller Central's
   country-specific image upload is the alternative for brand owners.
5. **Preview, then wait for an explicit OK.** Run `dryRun: true`, then the Amazon
   validation preview, show the user the exact changes per store, and start the real
   Action only after they approve.
6. **One store at a time.** Finish and check one store before you start the next.
   A problem then affects one store, not all of them.

## Configuration

- Read access to listings and A+ Content, and **Read and write** on each target Seller
  on the [Sellers & Vendors page](https://app.datadoe.com/sellers-and-vendors).
- Turn on the Actions you need in
  [Settings > Actions](https://app.datadoe.com/settings?tab=actions):
  `AMAZON_LISTINGS_FIND`, `AMAZON_LISTINGS_UPDATE_VERIFY`, `AMAZON_LISTINGS_UPDATE`,
  and for A+ `AMAZON_APLUS_CONTENT_FIND`, `AMAZON_APLUS_CONTENT_VALIDATE`,
  `AMAZON_APLUS_CONTENT_ADD`, `AMAZON_APLUS_CONTENT_UPDATE`,
  `AMAZON_APLUS_CONTENT_PUBLISH`, `AMAZON_APLUS_CONTENT_ASINS_FIND`,
  `AMAZON_APLUS_CONTENT_ASINS_UPDATE` and `AMAZON_APLUS_CONTENT_PUBLISH_RECORDS_FIND`.
- For URL imports: a DataDoe API key, sent as the `datadoe-api-key` header. See
  [API keys](https://app.datadoe.com/hub/docs/basics/keys-and-service-accounts) in the DataDoe Hub.
- Before you build a payload, call `actions_details_schema_get` for the Action type
  and follow its fields exactly. Do not guess field names.

## Getting the files into DataDoe

Use `LISTING_IMAGES` for listing images and `APLUS_IMAGES` for A+ images. JPG, PNG and
TIFF files of up to 32 MB are accepted. A file lasts 12 hours by default
(`ttlHours`, up to 720), so start the Action before it expires.

| Where the image is                             | Use                                                                    | Size limit |
| ---------------------------------------------- | ---------------------------------------------------------------------- | ---------- |
| Small file the agent can read                  | MCP `files_create`, `uploadMode: INLINE`, `contentBase64`              | 0.5 MB     |
| Local file, agent can run a shell (Claude Code, Codex, Cursor) | MCP `files_create`, `uploadMode: UPLOAD_URL`, then `PUT` the file | 32 MB      |
| Public HTTPS URL on your content server or CDN | REST `POST /api/v1/files` with `sourceUrl`                             | 32 MB      |

Do not shrink or recompress images to fit the inline limit. Use `UPLOAD_URL` or a URL
import instead.

### Upload URL (MCP)

1. `files_create` with `name`, `group`, `type`, `sellerOrVendorId` and
   `uploadMode: "UPLOAD_URL"`. Do not send `contentBase64`.
2. Within 30 minutes, upload the bytes to the returned `uploadUrl`, with the content
   type that matches `type` (`image/jpeg`, `image/png` or `image/tiff`). Use the URL
   exactly as returned and do not print it in the chat:

   ```bash
   curl --fail -X PUT -H "Content-Type: image/jpeg" --upload-file ./hero-de.jpg "$UPLOAD_URL"
   ```

3. `files_get` until `status` is `UPLOADED`.

### Import from your content server (REST API)

`POST https://api.datadoe.com/api/v1/files` with the same fields plus `sourceUrl`:

```json
{
    "name": "hero-de.jpg",
    "group": "LISTING_IMAGES",
    "type": "JPG",
    "sellerOrVendorId": "SELLER_ID_FOR_AMAZON_DE",
    "sourceUrl": "https://images.example.com/products/hero-de.jpg"
}
```

The response is HTTP `202` with an import record. Wait 5 seconds, then poll
`GET /api/v1/files/{fileId}/import` until the status is `READY` (use the file) or
`FAILED` (fix the source and create a new file). Requirements:

- The URL must be public HTTPS on port 443 with TLS 1.3, and point at the final image.
  Redirects, credentials in the URL, IP addresses and private networks are rejected.
  DataDoe sends no cookies or custom headers. A signed URL works while it stays valid.
- The server must return the image itself, with a matching image content type or
  `application/octet-stream`, and no compression encoding.
- An Organization can submit up to 5 imports per minute. On HTTP `429`
  (`FILE_IMPORT_RATE_LIMITED`), wait for `Retry-After` and continue.

## Step-by-step workflow

### Phase 1 - Plan (read only)

1. **Map stores.** `sellers_and_vendors_list`; note each target store's
   `sellerOrVendorId` and marketplace. Confirm the store list and the language per
   store with the user.
2. **Map SKUs.** For each store, find the SKUs or ASINs in scope. In a mirrored EU
   catalog the SKU is often the same in every store, but check it per store.
3. **Snapshot what each store has now.** Run `AMAZON_LISTINGS_FIND` for each store
   separately and record, per SKU, the current `main_product_image_locator`,
   `other_product_image_locator_1` to `_8` and `swatch_product_image_locator`
   values. For A+, run `AMAZON_APLUS_CONTENT_PUBLISH_RECORDS_FIND` for the ASINs and
   `AMAZON_APLUS_CONTENT_FIND` for the documents, and keep the full output. When the
   ASIN links of a document will change, also run `AMAZON_APLUS_CONTENT_ASINS_FIND`
   for it and keep the full ASIN list. Check that result for a `nextPageToken`: with
   one, the list is incomplete and the ASIN links of that document cannot be changed
   safely (ground rule 3). For every ASIN that will be added to a document, note from
   the publish records which A+ document or Brand Story it shows today: the new one
   replaces a published one of the same kind once Amazon approves it. This snapshot
   is the rollback plan.
4. **Build the change plan** as a table: store, SKU or A+ document, slot or module,
   current value, new file, language. Mark slots that stay unchanged. Ask the user to
   confirm the plan, especially any removal.

### Phase 2 - Prepare files

5. Upload or import each new file for its own store (see above). Keep a map of
   store + slot to file UUID. Check every file is `UPLOADED` and not near expiry.

### Phase 3 - Preview, approve, apply (per store)

6. **Listing images.** `actions_start` with `type: "AMAZON_LISTINGS_UPDATE"`, the
   store's `sellerOrVendorId`, `dryRun: true` and only the changed slots:

   ```json
   {
       "type": "AMAZON_LISTINGS_UPDATE",
       "sellerOrVendorId": "SELLER_ID_FOR_AMAZON_DE",
       "dryRun": true,
       "details": {
           "changes": [{ "sku": "SKU-1", "images": { "mainImage": "FILE_ID_HERO_DE" } }]
       }
   }
   ```

   When the dryRun is valid, run `AMAZON_LISTINGS_UPDATE_VERIFY` with the same
   details. It asks Amazon to validate the change without making it. Fix every issue
   it returns.
7. **A+ Content.** Take the document from `AMAZON_APLUS_CONTENT_FIND`, change only the
   modules or images you planned, and keep the rest. Set `locale` to the store's
   language, for example `de-DE` for amazon.de or `en-GB` for amazon.co.uk. Reference
   new images by `fileId` (an `APLUS_IMAGES` file for this store) and keep existing
   images by their `uploadDestinationId`. Include `imageCropSpecification` on every
   image. Remove `publicImageUrls` from FIND output before you send it. Run
   `AMAZON_APLUS_CONTENT_VALIDATE` and fix every issue.
8. **Show and ask.** Show the user, per store, the before and after for each slot or
   module and the preview results. When the ASIN links of an A+ document change, show
   its ASIN list before and after as well, with the ASINs added and removed, and say
   for each added ASIN which published document of the same kind the new one will
   replace. Wait for an explicit OK. Then run the same request with `dryRun: false`:
   - Listing images: `AMAZON_LISTINGS_UPDATE`.
   - A+, in this order: `AMAZON_APLUS_CONTENT_UPDATE` (or `AMAZON_APLUS_CONTENT_ADD`
     for new content) when the content changes, `AMAZON_APLUS_CONTENT_ASINS_UPDATE`
     when the ASIN links change, and last `AMAZON_APLUS_CONTENT_PUBLISH` to submit
     the document for Amazon approval. Submit it also when only the ASIN links
     changed: either change sets an approved document back to draft (ground rule 3).
     The ASIN request holds the complete list for the document, in one item: every
     ASIN from the snapshot that stays, plus the new ones, 100 at most. With an
     incomplete snapshot or a longer list, do not run it.
   Poll `actions_get` until the status is final. `COMPLETED` means Amazon accepted
   the request, not that the store shows it yet.

### Phase 4 - Verify each store

9. Amazon usually processes listing changes within minutes to a few hours, and up to
   eight hours under high load. A+ Content also needs Amazon approval. Then, for each
   store **separately**:
   - `AMAZON_LISTINGS_FIND` and compare the image locators with the plan.
   - For A+, the `status` of the document in `AMAZON_APLUS_CONTENT_FIND` and
     `AMAZON_APLUS_CONTENT_PUBLISH_RECORDS_FIND` for the ASINs. `DRAFT` after a
     change means the document was not submitted again, `SUBMITTED` that Amazon is
     still reviewing it, `REJECTED` that it needs a revision. An ASIN on the list of
     a document shows it only once a publish record names that document. Amazon asks
     not to check the approval status of a document more than once an hour.
   - Open the product page in that store and check the hero image and gallery.
   - Check that the other stores still show their own images and A+ Content.
10. If a store shows the wrong image or lost an image, stop the rollout. Restore it
    by uploading the original image file again for that slot of that store. Do not
    continue with the other stores until the cause is clear.

## Output format

1. **Plan table** (before any write): store, SKU/ASIN or A+ document, slot or module,
   current, new, language, removal yes/no.
2. **Preview results** per store: dryRun and Amazon validation result, issues fixed.
3. **Applied** per store: Action IDs and final status.
4. **Verification** per store: what the store shows now, and anything still pending
   (Amazon processing or A+ approval) with when to check again.

## Quality self-check

- Did I use one Action per store, with files created for that same store?
- Does every change send only the slots the user asked to change, with no unplanned
  `null`?
- Does every A+ update keep all modules that should stay?
- Does every change of A+ ASIN links send the complete list, so that no ASIN loses
  its content by being left out?
- Was the ASIN list read in full (no `nextPageToken`), does it fit into one request
  (100 ASINs at most), and did the user see the ASINs added and removed before the OK?
- After a change to an A+ document or to its ASIN links, was the document submitted
  for approval again, as the last step, and did the user see which published content
  the new document replaces?
- Did I run dryRun and the Amazon preview, and get an explicit OK before the write?
- Did I verify each store separately, including stores I did not change?

## Common mistakes

- Squeezing images under the inline limit instead of using `UPLOAD_URL` or a URL
  import. The image on Amazon then loses quality for no reason.
- Reusing a file created for one store in another store's Action. DataDoe rejects it;
  create the file for each store.
- Sending a full gallery with `null` for "empty" slots, which removes images.
- Sending an A+ update with only the changed module, which drops the other modules.
- Sending only the new ASINs to `AMAZON_APLUS_CONTENT_ASINS_UPDATE`. The list is
  replaced, so the ASINs that were linked before lose the content.
- Taking the first page of the ASIN list for the whole list, or splitting a list of
  more than 100 ASINs over two requests. Either way ASINs lose the content.
- Changing the ASIN links after `AMAZON_APLUS_CONTENT_PUBLISH`, or not submitting the
  document at all when only the links changed. It stays in draft, and the new ASINs
  never show it.
- Checking several stores in one catalog request and assuming they match. Check each
  store on its own.
- Treating `COMPLETED` as "live". Amazon can take hours, and A+ needs approval.

## Notes

- See the DataDoe Hub pages
  [Actions: Listing images](https://app.datadoe.com/hub/docs/datadoe-actions/listing-images)
  and [Files](https://app.datadoe.com/hub/docs/datadoe-features/files) for all fields.
- Text changes (title, bullets) per language use `AMAZON_LISTINGS_UPDATE` or
  `AMAZON_LISTINGS_DETAILS_UPDATE` with the store's language tag. Keep them in a
  separate change from images when you want to review them separately.
- Premium A+ videos use the `APLUS_VIDEOS` group and `AMAZON_APLUS_MEDIA_ADD`.
