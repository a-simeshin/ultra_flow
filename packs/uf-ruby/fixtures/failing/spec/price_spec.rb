# frozen_string_literal: true

require_relative '../lib/price'

RSpec.describe 'price' do
  it 'charges for two items' do
    expect(price(7)).to eq(14)
  end
end
