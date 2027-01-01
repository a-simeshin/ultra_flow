import { Component } from "@angular/core";
import { price } from "./price";

@Component({ selector: "app-cart", templateUrl: "./cart.html" })
export class Cart {
  total = price(4);
}
