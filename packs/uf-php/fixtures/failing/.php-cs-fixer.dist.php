<?php

use PhpCsFixer\Config;
use PhpCsFixer\Finder;

return (new Config())
    ->setRules(['@PSR12' => true])
    ->setFinder((new Finder())->in(__DIR__.'/src'));
