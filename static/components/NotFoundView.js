/* 404 Not Found View (also displayed to non-admins visiting /admin) */

const NotFoundView = {
  template: `
    <div class="d-flex align-items-center justify-content-center py-5">
      <div class="ef-card text-center" style="max-width: 460px; width: 100%;">
        <div class="fs-1 mb-2" style="color: var(--ef-accent);">
          <i class="bi bi-signpost-split" aria-hidden="true"></i>
        </div>
        <h1 class="h3 mb-2">Page Not Found</h1>
        <p class="text-muted mb-4">
          The page you tried to open does not exist or requires administrator access.
        </p>
        <router-link to="/" class="btn btn-ef-primary">
          <i class="bi bi-house-door me-1" aria-hidden="true"></i>Back to Dashboard
        </router-link>
      </div>
    </div>
  `,
};

