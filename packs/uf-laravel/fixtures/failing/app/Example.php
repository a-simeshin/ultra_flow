<?php

/** @return int */
function invoiceTotal(int $price, int $quantity)
{
    return  (string) ($price * $quantity);
}
