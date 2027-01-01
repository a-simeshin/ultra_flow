<?php

use PHPUnit\Framework\TestCase;

require_once __DIR__.'/../src/Example.php';

final class ExampleTest extends TestCase
{
    public function testTotalInCents(): void
    {
        self::assertSame(750, orderTotal(250, 3));
    }
}
