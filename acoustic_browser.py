from acoustic_waves.app import create_app
app=create_app()
app.site_url='./index.html'
app.servable()
