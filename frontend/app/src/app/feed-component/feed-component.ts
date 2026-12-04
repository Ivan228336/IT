import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TablerIconComponent } from '@tabler/icons-angular';

@Component({
  selector: 'app-feed-component',
  imports: [RouterLink, TablerIconComponent],
  templateUrl: './feed-component.html',
  styleUrl: './feed-component.scss',
})
export class FeedComponent {
  dummyItems = Array.from({ length: 200 }, (_, i) => i);
}
