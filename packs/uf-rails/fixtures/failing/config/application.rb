require 'rails'
require 'action_controller/railtie'
require 'rails/test_unit/railtie'

class FixtureApp < Rails::Application
  config.load_defaults 8.1
  config.eager_load = false
  config.secret_key_base = 'test-only'
end
