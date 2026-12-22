from bugscout.reporting import write_report


def test_report_includes_source_map_and_browser_correlation(tmp_path):
    observation = {
        "url": "http://127.0.0.1:5173/orders/42",
        "pages_visited": 1,
        "project_map": {
            "routes": [{"path": "/orders/:id", "source": "src/routes.tsx", "line": 8}],
            "forms": [{"source": "src/Checkout.tsx"}],
            "api_endpoints": [{"path": "/api/orders", "source": "src/api.ts", "line": 4}],
            "components": [{"name": "OrdersPage", "source": "src/OrdersPage.tsx"}],
        },
        "pages": [{
            "url": "http://127.0.0.1:5173/orders/42",
            "source_location": {
                "route": "/orders/:id",
                "source": "src/routes.tsx",
                "line": 8,
                "kind": "route-config",
            },
        }],
    }

    json_path, markdown_path = write_report(observation, [], tmp_path)

    markdown = markdown_path.read_text(encoding="utf-8")
    assert "Project source map" in markdown
    assert "Browser page to source correlation" in markdown
    assert "src/routes.tsx" in markdown
    assert "src/api.ts" in markdown
    assert json_path.exists()
