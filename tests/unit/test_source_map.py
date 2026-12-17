from bugscout.project_analyzer.source_map import correlate_runtime_url, extract_project_map


def test_extracts_routes_forms_api_paths_and_component_hints(tmp_path):
    app = tmp_path / "src"
    app.mkdir()
    source = app / "CheckoutPage.tsx"
    source.write_text(
        '''
import React from "react";
export function CheckoutPage() {
  return (
    <>
      <Route path="/checkout/:orderId" element={<CheckoutPage />} />
      <form action="/api/checkout" method="post">
        <input name="email" type="email" required />
        <input name="password" type="password" />
      </form>
    </>
  );
}
const loadOrder = () => fetch("/api/orders?token=private");
''',
        encoding="utf-8",
    )

    result = extract_project_map(tmp_path, [source])

    assert any(route["path"] == "/checkout/:orderId" for route in result["routes"])
    assert result["forms"][0]["action"] == "/api/checkout"
    assert result["forms"][0]["method"] == "post"
    assert result["forms"][0]["fields"][0]["name"] == "email"
    assert result["forms"][0]["fields"][0]["required"] is True
    assert any(item["path"] == "/api/orders" for item in result["api_endpoints"])
    assert any(item["name"] == "CheckoutPage" for item in result["components"])
    assert "private" not in repr(result)


def test_extracts_next_app_router_filesystem_routes(tmp_path):
    route_file = tmp_path / "app" / "products" / "[productId]" / "page.tsx"
    route_file.parent.mkdir(parents=True)
    route_file.write_text("export default function ProductPage() { return null }", encoding="utf-8")

    result = extract_project_map(tmp_path, [route_file])

    assert result["routes"] == [{
        "path": "/products/[productId]",
        "source": "app/products/[productId]/page.tsx",
        "line": 1,
        "kind": "next-app-router",
    }]


def test_correlates_runtime_url_to_dynamic_source_route():
    routes = [{
        "path": "/orders/:orderId",
        "source": "src/routes/orders.tsx",
        "line": 12,
        "kind": "react-router",
    }]

    match = correlate_runtime_url("http://127.0.0.1:5173/orders/123?tab=items", routes)

    assert match == {
        "route": "/orders/:orderId",
        "source": "src/routes/orders.tsx",
        "line": 12,
        "kind": "react-router",
    }


def test_ignores_external_and_non_path_api_urls(tmp_path):
    source = tmp_path / "api.ts"
    source.write_text(
        'fetch("https://example.com/api"); fetch("data:text/plain,hello");',
        encoding="utf-8",
    )

    result = extract_project_map(tmp_path, [source])

    assert result["api_endpoints"] == []


def test_project_map_never_exposes_source_literals(tmp_path):
    source = tmp_path / "src" / "api.ts"
    source.parent.mkdir()
    source.write_text(
        'const privateValue = "SOURCE_SECRET"; fetch("/api/profile?token=SOURCE_SECRET");',
        encoding="utf-8",
    )

    result = extract_project_map(tmp_path, [source])

    assert "SOURCE_SECRET" not in repr(result)
    assert result["api_endpoints"][0]["path"] == "/api/profile"



def test_extracts_dynamic_fetch_and_local_server_api_routes(tmp_path):
    source = tmp_path / "vite.config.js"
    source.write_text(
        """
fetch(`/api/users/${userId}?include=private`);
if (url.pathname === "/api/health" && request.method === "GET") {}
app.post("/api/login", handler);
""",
        encoding="utf-8",
    )

    result = extract_project_map(tmp_path, [source])

    endpoints = {(item["path"], item["kind"]) for item in result["api_endpoints"]}
    assert ("/api/users/:param", "fetch-template") in endpoints
    assert ("/api/health", "pathname-match") in endpoints
    assert ("/api/login", "server-route") in endpoints
    assert "private" not in repr(result)
    assert "userId" not in repr(result)


def test_form_extraction_excludes_submit_buttons_from_fields(tmp_path):
    source = tmp_path / "LoginPage.jsx"
    source.write_text(
        '''
<form method="post">
  <input name="email" type="email" required />
  <input name="password" type="password" required />
  <button type="submit">Sign in</button>
</form>
''',
        encoding="utf-8",
    )

    result = extract_project_map(tmp_path, [source])

    assert [field["tag"] for field in result["forms"][0]["fields"]] == [
        "input",
        "input",
    ]
    assert all(field["tag"] != "button" for field in result["forms"][0]["fields"])


def test_prefers_static_route_over_dynamic_route():
    routes = [
        {"path": "/users/:userId", "source": "src/dynamic.tsx", "line": 3, "kind": "route-config"},
        {"path": "/users/settings", "source": "src/settings.tsx", "line": 8, "kind": "route-config"},
    ]

    match = correlate_runtime_url("http://127.0.0.1:5173/users/settings", routes)

    assert match["source"] == "src/settings.tsx"


def test_matches_next_catch_all_route():
    routes = [
        {"path": "/docs/[...slug]", "source": "app/docs/[...slug]/page.tsx", "line": 1, "kind": "next-app-router"}
    ]

    match = correlate_runtime_url("http://127.0.0.1:5173/docs/guides/setup/windows", routes)

    assert match["source"] == "app/docs/[...slug]/page.tsx"


def test_extracts_laravel_route_and_does_not_read_secret_named_source(tmp_path):
    source = tmp_path / "routes.php"
    source.write_text("Route::get('/api/products/{product}', [ProductController::class, 'show']);", encoding="utf-8")
    secret = tmp_path / "credentials.ts"
    secret.write_text("fetch('/api/should-not-be-read');", encoding="utf-8")

    result = extract_project_map(tmp_path, [source, secret])

    assert any(route["path"] == "/api/products/{product}" and route["kind"] == "laravel" for route in result["routes"])
    assert all(item["source"] != "credentials.ts" for item in result["api_endpoints"])


def test_source_map_bounds_form_method_and_rejects_malformed_runtime_url(tmp_path):
    source = tmp_path / "form.html"
    source.write_text('<form method="' + ("x" * 1000) + '"><input name="email"></form>', encoding="utf-8")

    result = extract_project_map(tmp_path, [source])

    assert len(result["forms"][0]["method"]) == 12
    assert correlate_runtime_url("http://[invalid", [{"path": "/"}]) is None
