require_relative '../../config/environment'
require 'rails/test_help'

class GreetingTest < ActionDispatch::IntegrationTest
  test 'escapes the supplied name' do
    get '/hello', params: { name: '<b>Ada</b>' }
    assert_response :success
    assert_equal '&lt;b&gt;Ada&lt;/b&gt;', response.body.strip
  end
end
