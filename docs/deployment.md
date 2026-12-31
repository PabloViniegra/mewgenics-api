# Deployment

How the official instance runs on Google Cloud, and how to set up your own with accounts and a
website. To use the API yourself, [Docker](../README.md#run-it) is enough.

- **Firebase Hosting** serves the website and passes `/v1`, `/auth`, `/docs`, `/openapi.json` and `/mcp` to
  the API ([firebase.json](../firebase.json)).
- **Cloud Run** runs the API, with the game data inside its image. It stops when nobody uses it and
  is limited to one instance, because the request limits are counted in memory.
- **Firestore** holds accounts, key hashes and daily counters.
- **GitHub Actions** deploys each push to `main` that passes CI, and refreshes the data every Monday
  ([refresh.yml](../.github/workflows/refresh.yml)). It signs in with a short-lived identity, so
  there is no Google Cloud key to store.

The project needs a billing account. With little traffic, use stays within or close to the
[free tier](https://docs.cloud.google.com/free/docs/free-cloud-features).

## Set it up

You need `gcloud`, `firebase` and `gh`, signed in. Choose the names first. The project id is unique
in all Google Cloud, cannot be changed and becomes the address of the website:

```sh
PROJECT=mewgenics-api
REGION=europe-west1
REPO=PabloViniegra/mewgenics-api
BILLING=000000-000000-000000   # gcloud billing accounts list
PUBLIC_URL=https://$PROJECT.web.app
```

The region is also written in `firebase.json` and `deploy.yml`.

### 1. Project and budget

```sh
gcloud projects create $PROJECT --name="Mewgenics API"
gcloud billing projects link $PROJECT --billing-account=$BILLING
gcloud services enable run.googleapis.com artifactregistry.googleapis.com \
  firestore.googleapis.com secretmanager.googleapis.com iamcredentials.googleapis.com \
  sts.googleapis.com firebase.googleapis.com firebasehosting.googleapis.com \
  billingbudgets.googleapis.com --project=$PROJECT
gcloud billing budgets create --billing-account=$BILLING --billing-project=$PROJECT \
  --display-name="Mewgenics API" --budget-amount=2EUR --filter-projects=projects/$PROJECT \
  --threshold-rule=percent=0.5 --threshold-rule=percent=1.0
firebase projects:addfirebase $PROJECT
```

The budget must be in the currency of the billing account. It sends an email; it does not stop
anything.

### 2. Storage

The location of Firestore cannot be changed later.

```sh
gcloud firestore databases create --location=$REGION --delete-protection --project=$PROJECT
gcloud firestore fields ttls update expires_at --collection-group=usage --enable-ttl \
  --project=$PROJECT
gcloud artifacts repositories create mewgenics-api --repository-format=docker \
  --location=$REGION --disable-vulnerability-scanning --project=$PROJECT
cat > /tmp/cleanup.json <<'JSON'
[
  {"name": "keep-recent", "action": {"type": "Keep"}, "mostRecentVersions": {"keepCount": 3}},
  {"name": "delete-others", "action": {"type": "Delete"}, "condition": {"tagState": "any"}}
]
JSON
gcloud artifacts repositories set-cleanup-policies mewgenics-api --location=$REGION \
  --policy=/tmp/cleanup.json --no-dry-run --project=$PROJECT
```

### 3. Sign-in applications

Create an OAuth application in [GitHub](https://github.com/settings/applications/new) and another in
[Discord](https://discord.com/developers/applications), apart from the ones you use locally. Their
callback addresses are `$PUBLIC_URL/auth/github/callback` and `$PUBLIC_URL/auth/discord/callback`.

Store the two client secrets; each command waits for you to paste one and press Enter:

```sh
for name in github-client-secret discord-client-secret; do
  printf '%s: ' $name; read -rs value; echo
  printf '%s' "$value" | gcloud secrets create $name --data-file=- --project=$PROJECT
done; unset value
openssl rand -base64 48 | tr -d '\n' |
  gcloud secrets create session-secret --data-file=- --project=$PROJECT
```

Replacing `session-secret` signs everybody out and invalidates every API key.

### 4. The API

The service starts with a sample image, which the first deployment replaces:

```sh
GITHUB_ID=   # client id of the GitHub application
DISCORD_ID=  # client id of the Discord application
API=api-runtime@$PROJECT.iam.gserviceaccount.com

gcloud iam service-accounts create api-runtime --project=$PROJECT
gcloud projects add-iam-policy-binding $PROJECT --member=serviceAccount:$API \
  --role=roles/datastore.user --condition=None
for name in session-secret github-client-secret discord-client-secret; do
  gcloud secrets add-iam-policy-binding $name --member=serviceAccount:$API \
    --role=roles/secretmanager.secretAccessor --project=$PROJECT
done

gcloud run deploy mewgenics-api --image=us-docker.pkg.dev/cloudrun/container/hello \
  --region=$REGION --project=$PROJECT --service-account=$API --allow-unauthenticated \
  --min=0 --max=1 --cpu=1 --memory=512Mi --timeout=60 \
  --set-env-vars="MEWGENICS_ACCOUNTS=true,MEWGENICS_PUBLIC_URL=$PUBLIC_URL,FASTAPI_PUBLIC_URL=$PUBLIC_URL,GOOGLE_CLOUD_PROJECT=$PROJECT,MEWGENICS_GITHUB_CLIENT_ID=$GITHUB_ID,MEWGENICS_DISCORD_CLIENT_ID=$DISCORD_ID" \
  --set-secrets="MEWGENICS_SECRET=session-secret:latest,MEWGENICS_GITHUB_CLIENT_SECRET=github-client-secret:latest,MEWGENICS_DISCORD_CLIENT_SECRET=discord-client-secret:latest"
```

The deployment workflow updates the image and sets the MCP host allowlist from the public URL and
the Cloud Run service URL. The new version starts without traffic, at an address with the
`candidate` tag. It gets the traffic only if it answers there, refuses a request without a key and
lists its MCP tools. Until then it counts request limits apart from the live version, with one
instance at most. The workflow then publishes the website and checks both again through Firebase
Hosting. None of this reaches Firestore, which needs a real key.

The container disables Uvicorn access logs because OAuth callback URLs carry a code and state.
Cloud Run creates its own [request logs](https://docs.cloud.google.com/run/docs/logging).
Before enabling sign-in, add this exclusion to the `_Default` sink and any other sink that
stores or exports these requests in Cloud Logging's Logs Router:

```text
resource.type="cloud_run_revision"
resource.labels.service_name="mewgenics-api"
log_id("run.googleapis.com/requests")
httpRequest.requestUrl =~ "/auth/(github|discord)/callback"
```

Check that a test sign-in leaves no callback URL in those destinations. Apply the same rule
to any proxy that records request URLs.

### 5. Deployments from GitHub

Only workflows on the `main` branch of this repository can act as the `deploy` account:

```sh
DEPLOY=deploy@$PROJECT.iam.gserviceaccount.com
REPO_ID=$(gh api repos/$REPO --jq .id)
NUMBER=$(gcloud projects describe $PROJECT --format='value(projectNumber)')
POOL=projects/$NUMBER/locations/global/workloadIdentityPools/github

gcloud iam service-accounts create deploy --project=$PROJECT
gcloud iam workload-identity-pools create github --location=global --project=$PROJECT
gcloud iam workload-identity-pools providers create-oidc repository --location=global \
  --workload-identity-pool=github --project=$PROJECT \
  --issuer-uri=https://token.actions.githubusercontent.com \
  --attribute-mapping="google.subject=assertion.sub,attribute.repository_id=assertion.repository_id" \
  --attribute-condition="assertion.repository_id == '$REPO_ID' && assertion.ref == 'refs/heads/main'"
gcloud iam service-accounts add-iam-policy-binding $DEPLOY --project=$PROJECT \
  --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/$POOL/attribute.repository_id/$REPO_ID"

gcloud run services add-iam-policy-binding mewgenics-api --region=$REGION --project=$PROJECT \
  --member=serviceAccount:$DEPLOY --role=roles/run.developer
gcloud iam service-accounts add-iam-policy-binding $API --project=$PROJECT \
  --member=serviceAccount:$DEPLOY --role=roles/iam.serviceAccountUser
gcloud artifacts repositories add-iam-policy-binding mewgenics-api --location=$REGION \
  --project=$PROJECT --member=serviceAccount:$DEPLOY --role=roles/artifactregistry.writer
for role in firebasehosting.admin run.viewer serviceusage.apiKeysViewer \
  serviceusage.serviceUsageConsumer; do
  gcloud projects add-iam-policy-binding $PROJECT --member=serviceAccount:$DEPLOY \
    --role=roles/$role --condition=None
done

gh variable set GCP_WORKLOAD_PROVIDER --repo $REPO --body "$POOL/providers/repository"
gh variable set PUBLIC_URL --repo $REPO --body "$PUBLIC_URL"
gh variable set GCP_PROJECT --repo $REPO --body "$PROJECT"
```

Without the `GCP_PROJECT` variable the workflows skip the deployment. Push to `main`, or run the
_Refresh data_ workflow, to deploy for the first time.

## Content policy

`firebase.json` sends a `Content-Security-Policy-Report-Only` header: browsers write what it would
refuse in their console, and refuse nothing. The browser tests already enforce it on the website.
After checking the console of the live pages, `/docs` included, move its value to
`Content-Security-Policy`, together with `frame-ancestors 'none'`. The two tests that read the
header, `tests/test_hosting.py` and `web/e2e/site.ts`, need the new name.

## When something fails

- **The refresh fails:** if it stops before its commit, nothing is published and the previous data
  stays. If validation stopped it, find out what changed in the wiki. If a resource lost more than
  5% of its records or a published id disappeared for a good reason, refresh the snapshot on your
  computer: run `build`, `download` and `build --record-changes` with the `--allow-removed` options
  that the error lists, plus `--allow-shrink` for the 5%. Then push `data/raw` and
  `data/changes.json`.
- **CI says that published ids were removed:** the code or the data of the commit removes ids that
  are live. If that is intended, also when it reverts a commit that added them, build the published
  version, go to the new one, run `build --record-changes` with the options of the error and commit
  `data/changes.json`.
- **The new version fails before it gets traffic:** the previous one keeps answering and the website
  does not change. The logs of the new revision say why. Its `candidate` address is closed at the
  end. If that step failed, close it with `gcloud run services update-traffic mewgenics-api
  --remove-tags=candidate`.
- **Requests get a 503:** the API cannot reach Firestore. Its logs have `Firestore is unavailable`
  with the type of the error.
- **A bad version is live:** `gcloud run revisions list --service=mewgenics-api` shows the earlier
  ones, and `gcloud run services update-traffic mewgenics-api --to-revisions=<revision>=100` goes
  back to one. The next deployment that passes its checks takes the traffic again, also the one of
  the weekly refresh, so revert the change in `main` too. The website goes back from the release
  history of Hosting, in the Firebase console.
