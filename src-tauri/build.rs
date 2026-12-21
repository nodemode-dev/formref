fn main() {
    tauri_build::try_build(
        tauri_build::Attributes::new().app_manifest(
            tauri_build::AppManifest::new().commands(&[
                "window_configure",
                "window_state",
                "window_start_drag",
                "window_layout",
                "window_place",
                "app_ready",
                "desktop_entry_status",
                "desktop_entry_set",
                "ui_scale_get",
                "ui_scale_set",
                "titlebar_get",
                "titlebar_set",
                "window_store_set",
            ]),
        ),
    )
    .expect("FormRef desktop configuration failed");
}
