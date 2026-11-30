pkgdatadir = get_option('prefix') / get_option('datadir') / meson.project_name()
moduledir = pkgdatadir / 'elements'
gnome = import('gnome')

gnome.compile_resources('elements',
  'elements.gresource.xml',
  gresource_bundle: true,
  install: true,
  install_dir: pkgdatadir,
)

python = import('python')

conf = configuration_data()
conf.set('PYTHON', python.find_installation('python3').full_path())
conf.set('VERSION', meson.project_version())
conf.set('localedir', get_option('prefix') / get_option('localedir'))
conf.set('pkgdatadir', pkgdatadir)

configure_file(
  input: 'elements.in',
  output: 'elements',
  configuration: conf,
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x'
)

elements_sources = [
  '__init__.py',
  'coloring.py',
  'electrons.py',
  'filtering.py',
  'main.py',
  'models.py',
  'navigation.py',
  'preferences.py',
  'settings.py',
  'window.py',
  'zoom.py',
]

install_data(elements_sources, install_dir: moduledir)
install_subdir('data', install_dir: moduledir, exclude_directories: ['__pycache__'])
install_subdir('widgets', install_dir: moduledir, exclude_directories: ['__pycache__'])
