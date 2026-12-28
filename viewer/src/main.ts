import { mount } from 'svelte';
import '@fontsource-variable/archivo/wdth.css';
import './app.css';
import App from './App.svelte';
import { startHeartbeat } from './lib/data';

mount(App, { target: document.getElementById('app')! });
startHeartbeat();
