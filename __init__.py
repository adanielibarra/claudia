def classFactory(iface):  # noqa: N802 (QGIS API name)
    from .plugin import ClaudiaPlugin
    return ClaudiaPlugin(iface)
