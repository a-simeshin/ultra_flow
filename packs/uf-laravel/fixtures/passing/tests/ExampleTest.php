<?php

use PHPUnit\Framework\TestCase;

require_once __DIR__.'/../app/Example.php';

final class ExampleTest extends TestCase
{
    public function testTotalInCents(): void
    {
        self::assertSame(750, invoiceTotal(250, 3));
    }
}
