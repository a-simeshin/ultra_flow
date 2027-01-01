Rails.application.routes.draw do
  get '/hello', to: 'greetings#show'
end
